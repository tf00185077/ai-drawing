#requires -Version 7.0
#requires -RunAsAdministrator
# Attended maintenance only. The operator must drain and stop the registered service first.
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)][ValidatePattern('\A[0-9a-f]{40}\z', Options = 'None')][string]$ExpectedCommit,
    [Parameter(Mandatory)][string]$OperatorAccount,
    [Parameter(Mandatory)][switch]$LegacyWritersIsolated
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$installed = Join-Path ([Environment]::GetFolderPath('ProgramFiles')) 'AI Drawing Services'
$source = Join-Path $installed 'release-bootstrap'
$root = Join-Path ([Environment]::GetFolderPath('CommonApplicationData')) 'AI-Drawing-WindowsRelease'
$service = 'AIDrawingBackend'
$admin = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
$system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$serviceSid = [Security.Principal.NTAccount]::new("NT SERVICE\$service").Translate([Security.Principal.SecurityIdentifier])
$operator = [Security.Principal.NTAccount]::new($OperatorAccount).Translate([Security.Principal.SecurityIdentifier])
$comfy = [Security.Principal.NTAccount]::new('NT SERVICE\AIDrawingComfyUI').Translate([Security.Principal.SecurityIdentifier])
$trusted = @($admin.Value, $system.Value, 'S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464')

function Assert-ProtectedInput([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unexpected link at $Path" }
    $acl = Get-Acl -LiteralPath $Path
    if ($acl.GetOwner([Security.Principal.SecurityIdentifier]).Value -notin $trusted) {
        throw "Expected a protected owner at $Path"
    }
    $writes = [Security.AccessControl.FileSystemRights]'Write,Delete,DeleteSubdirectoriesAndFiles,ChangePermissions,TakeOwnership'
    foreach ($rule in $acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])) {
        if ($rule.AccessControlType -eq 'Allow' -and ($rule.FileSystemRights -band $writes) -and
            $rule.IdentityReference.Value -notin $trusted) { throw "Untrusted write access to $Path" }
    }
}

function Set-ReleaseDirectory([string]$Name, [string]$ServiceAccess, [string]$OperatorAccess) {
    $path = Join-Path $root $Name
    if (Test-Path -LiteralPath $path) { throw "Refusing to replace $path" }
    $null = New-Item -ItemType Directory -Path $path
    $acl = [Security.AccessControl.DirectorySecurity]::new()
    $acl.SetAccessRuleProtection($true, $false)
    $acl.SetOwner($admin)
    foreach ($grant in @(@($admin, 'FullControl'), @($system, 'FullControl'),
                         @($serviceSid, $ServiceAccess), @($operator, $OperatorAccess))) {
        $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
            $grant[0], $grant[1], 'ObjectInherit,ContainerInherit', 'None', 'Allow'))
    }
    Set-Acl -LiteralPath $path -AclObject $acl
}

if ($PSScriptRoot -ne $source -or -not $LegacyWritersIsolated) {
    throw 'Use the reviewed protected release-bootstrap directory after isolating old writers.'
}
if (-not (Get-CimInstance Win32_UserAccount -Filter "SID='$($operator.Value)'")) { throw 'Expected an operator account.' }
if ((Get-Service -Name $service).Status -ne 'Stopped') { throw 'Stop after a verified drain first.' }
$optionsFile = Join-Path $installed 'windows-release.json'
$configFile = Join-Path $source 'unified.json'
$modules = @('service_runtime.py', 'release_store.py', 'release_child.py', 'release_handoff.py', 'release_journal.py',
             'release_trial.py', 'release_monitor.py', 'release_unified.py', 'release_build.py',
             'release_bundle.py', 'release_web.py', 'release_clients.py')
foreach ($path in @($installed, $source, $PSCommandPath, $configFile, $optionsFile, $root)) { Assert-ProtectedInput $path }
foreach ($name in $modules) { Assert-ProtectedInput (Join-Path $source $name) }
$options = Get-Content -LiteralPath $optionsFile -Raw | ConvertFrom-Json -AsHashtable
$config = Get-Content -LiteralPath $configFile -Raw | ConvertFrom-Json -AsHashtable
$supported = @('python', 'uv', 'node', 'npm_cli', 'wheelhouse', 'min_free_bytes', 'enabled',
               'discord_token_file', 'mcp_client', 'task_binding_sha256')
if (@($config.Keys | Where-Object { $_ -cnotin $supported }).Count) { throw 'Unexpected unified settings.' }
if ($config.ContainsKey('min_free_bytes') -and
    ($config.min_free_bytes -isnot [int64] -and $config.min_free_bytes -isnot [int] -or $config.min_free_bytes -le 0)) {
    throw 'Expected a positive free-space floor.'
}
if ($options.ContainsKey('unified') -or $options.root -ne $root) { throw 'Requires an existing Phase 6.5 installation.' }
$binding = Get-Content -LiteralPath (Join-Path $root 'private/bindings.json') -Raw | ConvertFrom-Json
$active = Get-Content -LiteralPath (Join-Path $root 'status/active.json') -Raw | ConvertFrom-Json
if ($binding.confirmed.commit -cne $ExpectedCommit -or $active.active -cne $ExpectedCommit -or
    -not $binding.confirmed.managed -or $binding.pending -or $binding.confirmed.tree -cne $active.tree) {
    throw 'Unexpected active release or pending change.'
}
foreach ($key in @('python', 'uv', 'node', 'npm_cli', 'wheelhouse')) {
    $path = $config[$key]
    if (-not [IO.Path]::IsPathFullyQualified($path)) { throw "Expected an absolute $key path" }
    Assert-ProtectedInput $path
    Assert-ProtectedInput (Split-Path -Parent $path)
    if ((Get-Item -LiteralPath $path -Force).PSIsContainer -ne ($key -eq 'wheelhouse')) {
        throw "Wrong path kind for $key"
    }
}
if (-not ($config.enabled -contains 'backend' -and $config.enabled -contains 'data')) {
    throw 'Missing core capabilities.'
}
if ($config.ContainsKey('task_binding_sha256') -and $config.task_binding_sha256 -cnotmatch '\A[0-9a-f]{64}\z') {
    throw 'Invalid task fingerprint.'
}
if ($config.ContainsKey('mcp_client') -and $config.mcp_client -cnotmatch '\A[a-zA-Z0-9_.:-]{1,128}\z') {
    throw 'Invalid MCP client name.'
}
if ($config.enabled -contains 'discord') {
    $token = $config.discord_token_file
    if (-not [IO.Path]::IsPathFullyQualified($token)) { throw 'Expected an absolute Discord token file.' }
    Assert-ProtectedInput (Split-Path -Parent $token)
    Assert-ProtectedInput $token
    if (-not (Test-Path -LiteralPath $token -PathType Leaf)) { throw 'Missing Discord token file.' }
    $acl = Get-Acl -LiteralPath $token
    foreach ($rule in $acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])) {
        if ($rule.AccessControlType -eq 'Allow' -and $rule.IdentityReference.Value -notin
            ($trusted + @($operator.Value, $serviceSid.Value))) { throw 'Discord credential access is too broad.' }
    }
}
foreach ($name in $modules) {
    $approved = Join-Path $binding.confirmed.checkout "scripts/windows-release/$name"
    if ((Get-FileHash -LiteralPath $approved).Hash -ne (Get-FileHash -LiteralPath (Join-Path $source $name)).Hash) {
        throw "Staged module differs from the approved installation at $name"
    }
}
# Import only the protected modules whose bytes were checked against the verified release.
$check = @'
import json, sys
from pathlib import Path
if sys.version_info[:2] != (3, 11):
    sys.exit("Expected Python 3.11")
sys.path.insert(0, sys.argv[1])
from release_unified import validated_enabled
validated_enabled(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8-sig")))
'@
& $config['python'] -I -B -S -c $check $source $configFile
if ($LASTEXITCODE -ne 0) { throw 'Invalid unified settings or incomplete protected modules.' }
if (-not $PSCmdlet.ShouldProcess($ExpectedCommit, 'Install held release coordinator in the stopped service')) { return }
$backup = Join-Path $installed ('pre-unified-' + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $backup
Copy-Item -LiteralPath $optionsFile -Destination $backup
foreach ($name in $modules) {
    $target = Join-Path $installed $name
    if (Test-Path -LiteralPath $target) {
        Assert-ProtectedInput $target
        Copy-Item -LiteralPath $target -Destination $backup
    }
}
Set-ReleaseDirectory 'clients' 'Modify' 'ReadAndExecute'
Set-ReleaseDirectory 'observations' 'ReadAndExecute' 'Modify'
Set-ReleaseDirectory 'npm-cache' 'Modify' 'ReadAndExecute'
$config['npm_cache'] = Join-Path $root 'npm-cache'
$config['legacy_isolated'] = $true
$options['unified'] = $config
# Install only pre-reviewed modules. A failure leaves the service stopped and the backup intact.
foreach ($name in $modules) {
    $target = Join-Path $installed $name
    Copy-Item -LiteralPath (Join-Path $source $name) -Destination $target -Force
    $acl = Get-Acl -LiteralPath $target
    foreach ($account in @($serviceSid, $comfy, $operator)) {
        $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($account, 'ReadAndExecute', 'Allow'))
    }
    Set-Acl -LiteralPath $target -AclObject $acl
}
[IO.File]::WriteAllText($optionsFile, ($options | ConvertTo-Json -Depth 12))
Write-Output "Installation staged. Backup at $backup. Seed the offline npm cache before attended startup."
