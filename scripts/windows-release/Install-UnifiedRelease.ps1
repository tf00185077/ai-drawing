#requires -Version 7.0
#requires -RunAsAdministrator
# Attended maintenance only. The operator must drain and stop the registered service first.
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)][ValidatePattern('\A[0-9a-f]{40}\z', Options = 'None')][string]$ExpectedCommit,
    [Parameter(Mandatory)][string]$OperatorAccount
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

if ((Get-Service -Name $service).Status -ne 'Stopped') { throw 'Stop after a verified drain first.' }
$optionsFile = Join-Path $installed 'windows-release.json'
$configFile = Join-Path $source 'unified.json'
$modules = @('service_runtime.py', 'release_store.py', 'release_child.py', 'release_handoff.py', 'release_journal.py',
             'release_trial.py', 'release_monitor.py', 'release_unified.py', 'release_build.py',
             'release_bundle.py', 'release_web.py', 'release_clients.py')
$options = Get-Content -LiteralPath $optionsFile -Raw | ConvertFrom-Json -AsHashtable
$config = Get-Content -LiteralPath $configFile -Raw | ConvertFrom-Json -AsHashtable
if ($options.ContainsKey('unified') -or $options.root -ne $root) { throw 'Requires an existing Phase 6.5 installation.' }
$binding = Get-Content -LiteralPath (Join-Path $root 'private/bindings.json') -Raw | ConvertFrom-Json
$active = Get-Content -LiteralPath (Join-Path $root 'status/active.json') -Raw | ConvertFrom-Json
if ($binding.confirmed.commit -cne $ExpectedCommit -or $active.active -cne $ExpectedCommit -or
    -not $binding.confirmed.managed -or $binding.pending -or $binding.confirmed.tree -cne $active.tree) {
    throw 'Unexpected active release or pending change.'
}
if (-not ($config.enabled -contains 'backend' -and $config.enabled -contains 'data')) {
    throw 'Missing core capabilities.'
}
foreach ($name in $modules) {
    $approved = Join-Path $binding.confirmed.checkout "scripts/windows-release/$name"
    if ((Get-FileHash -LiteralPath $approved).Hash -ne (Get-FileHash -LiteralPath (Join-Path $source $name)).Hash) {
        throw "Staged module differs from the approved installation at $name"
    }
}
if (-not $PSCmdlet.ShouldProcess($ExpectedCommit, 'Install held release coordinator in the stopped service')) { return }
$backup = Join-Path $installed ('pre-unified-' + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $backup
Copy-Item -LiteralPath $optionsFile -Destination $backup
foreach ($name in $modules) {
    $target = Join-Path $installed $name
    if (Test-Path -LiteralPath $target) {
        Copy-Item -LiteralPath $target -Destination $backup
    }
}
Set-ReleaseDirectory 'clients' 'Modify' 'ReadAndExecute'
Set-ReleaseDirectory 'observations' 'ReadAndExecute' 'Modify'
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
Write-Output "Installation staged. Backup at $backup."
