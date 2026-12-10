#requires -Version 7.0
#requires -RunAsAdministrator
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateNotNullOrEmpty()]
    [string]$OperatorAccount,

    [Parameter(Mandatory)]
    [ValidatePattern('\A[0-9a-f]{40}\z', Options = 'None')]
    [string]$ExpectedCommit,

    [Parameter(Mandatory)]
    [ValidatePattern('\A[0-9a-f]{40}\z', Options = 'None')]
    [string]$ExpectedTree,

    [ValidatePattern('\A[0-9a-f]{40}\z', Options = 'None')]
    [string]$BootstrapCommit,

    [ValidatePattern('\A[0-9a-f]{40}\z', Options = 'None')]
    [string]$BootstrapTree,

    [ValidatePattern('\A[^\p{Cc}]{1,256}\z')]
    [string]$BootstrapApprovalRef
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$bootstrapFields = [int]($PSBoundParameters.ContainsKey('BootstrapCommit')) +
    [int]($PSBoundParameters.ContainsKey('BootstrapTree')) +
    [int]($PSBoundParameters.ContainsKey('BootstrapApprovalRef'))
if ($bootstrapFields -notin 0, 3) {
    throw 'Supply the approved bootstrap commit, tree, and owner approval reference together.'
}
$hasBootstrapApproval = $bootstrapFields -eq 3
if ($hasBootstrapApproval -and ($BootstrapCommit -ceq $ExpectedCommit -or
        [string]::IsNullOrWhiteSpace($BootstrapApprovalRef) -or $BootstrapApprovalRef -cne $BootstrapApprovalRef.Trim())) {
    throw 'Supply a distinct bootstrap commit and its recorded owner approval reference.'
}

$serviceName = 'AIDrawingBackend'
$programFiles = [Environment]::GetFolderPath('ProgramFiles')
$programData = [Environment]::GetFolderPath('CommonApplicationData')
$installed = Join-Path $programFiles 'AI Drawing Services'
$packageRoot = Join-Path $installed 'release-bootstrap'
$root = Join-Path $programData 'AI-Drawing-WindowsRelease'
$git = Join-Path $programFiles 'Git\cmd\git.exe'
$bootstrap = Join-Path $installed 'windows-release.json'
$runtime = Join-Path $installed 'service_runtime.py'
$source = Join-Path $root 'source.git'
$modules = @('release_store.py', 'release_child.py', 'release_handoff.py', 'release_journal.py',
    'release_trial.py', 'release_monitor.py')
$admin = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')
$system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$operator = [Security.Principal.NTAccount]::new($OperatorAccount).Translate([Security.Principal.SecurityIdentifier])
$serviceSid = [Security.Principal.NTAccount]::new("NT SERVICE\$serviceName").Translate([Security.Principal.SecurityIdentifier])
$comfySid = [Security.Principal.NTAccount]::new('NT SERVICE\AIDrawingComfyUI').Translate([Security.Principal.SecurityIdentifier])
if (-not (Get-CimInstance Win32_UserAccount -Filter "SID='$($operator.Value)'")) {
    throw 'Specify the ordinary Windows user account that will submit releases.'
}

function Get-PlainItem([string]$Path, [switch]$Directory) {
    $item = Get-Item -LiteralPath $Path -Force
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.PSIsContainer -ne $Directory.IsPresent) {
        throw "Expected a plain file or directory at $Path."
    }
    return $item
}

function Assert-TrustedPackagePath([string]$Path, [switch]$Directory) {
    [void](Get-PlainItem $Path -Directory:$Directory)
    $acl = Get-Acl -LiteralPath $Path
    $trustedInstaller = 'S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464'
    $trusted = @($admin.Value, $system.Value, $trustedInstaller)
    $writeRights = [Security.AccessControl.FileSystemRights]'Write,Delete,DeleteSubdirectoriesAndFiles,ChangePermissions,TakeOwnership'
    if ($acl.GetOwner([Security.Principal.SecurityIdentifier]).Value -notin $trusted) {
        throw 'The release bootstrap package requires an administrator-managed owner.'
    }
    foreach ($rule in $acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])) {
        if ($rule.AccessControlType -eq 'Allow' -and ($rule.FileSystemRights -band $writeRights) -and
                $rule.IdentityReference.Value -notin $trusted) {
            throw 'An ordinary account can modify the release bootstrap package.'
        }
    }
}

function Invoke-InstallGit([string[]]$Arguments) {
    $start = [Diagnostics.ProcessStartInfo]::new($git)
    $start.UseShellExecute = $false
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    foreach ($name in @($start.Environment.Keys)) {
        if ($name -like 'GIT_*') { [void]$start.Environment.Remove($name) }
    }
    $start.Environment['GIT_CONFIG_NOSYSTEM'] = '1'
    $start.Environment['GIT_CONFIG_GLOBAL'] = 'NUL'
    foreach ($argument in $Arguments) { $start.ArgumentList.Add($argument) }
    $process = [Diagnostics.Process]::Start($start)
    try {
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        if (-not $process.WaitForExit(20000)) {
            $process.Kill($true)
            throw 'Local Git exceeded its installation time limit.'
        }
        [void]$stderr.GetAwaiter().GetResult()
        if ($process.ExitCode -ne 0) { throw "Local Git exited with code $($process.ExitCode)." }
        return $stdout.GetAwaiter().GetResult().Trim()
    } finally {
        $process.Dispose()
    }
}

function Set-ManagedAccess([string]$Path, [switch]$Directory, [array]$Rules = @()) {
    if ($Directory) {
        if (-not (Test-Path -LiteralPath $Path)) {
            [void](New-Item -Path $Path -ItemType Directory)
        }
        $acl = [Security.AccessControl.DirectorySecurity]::new()
        $inherit = [Security.AccessControl.InheritanceFlags]'ObjectInherit,ContainerInherit'
    } else {
        $acl = [Security.AccessControl.FileSecurity]::new()
        $inherit = [Security.AccessControl.InheritanceFlags]::None
    }
    [void](Get-PlainItem $Path -Directory:$Directory)
    $acl.SetAccessRuleProtection($true, $false)
    $acl.SetOwner($admin)
    foreach ($principal in @($admin, $system)) {
        $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
            $principal, 'FullControl', $inherit, 'None', 'Allow'))
    }
    foreach ($rule in $Rules) {
        $flags = if ($rule['Direct']) { 'None' } else { $inherit }
        $propagation = if ($rule['ChildrenOnly']) { 'InheritOnly' } else { 'None' }
        $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
            $rule.Sid, $rule.Rights, $flags, $propagation, 'Allow'))
    }
    Set-Acl -LiteralPath $Path -AclObject $acl
}

function Set-ManagedFile([string]$Path, [byte[]]$Bytes, [array]$Rules = @()) {
    $temp = Join-Path $installed ('.release-install-' + [guid]::NewGuid().ToString('N'))
    try {
        [IO.File]::WriteAllBytes($temp, $Bytes)
        Set-ManagedAccess $temp -Rules $Rules
        if (Test-Path -LiteralPath $Path) {
            [void](Get-PlainItem $Path)
            [IO.File]::Replace($temp, $Path, [NullString]::Value)
        } else {
            [IO.File]::Move($temp, $Path)
        }
        Set-ManagedAccess $Path -Rules $Rules
    } finally {
        [IO.File]::Delete($temp)
    }
}

function Get-BackendDefinition {
    Get-CimInstance Win32_Service -Filter "Name='$serviceName'"
}

function Test-BackendReady {
    $definition = Get-BackendDefinition
    if ($definition.State -ne 'Running') { return $false }
    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort 8001 -ErrorAction SilentlyContinue)
    if ($listeners.Count -ne 1 -or $listeners[0].LocalAddress -ne '127.0.0.1') { return $false }
    $ownerProcess = [uint32]$listeners[0].OwningProcess
    for ($step = 0; $step -lt 5 -and $ownerProcess -ne $definition.ProcessId; $step++) {
        $row = Get-CimInstance Win32_Process -Filter "ProcessId=$ownerProcess"
        if (-not $row) { return $false }
        $ownerProcess = [uint32]$row.ParentProcessId
    }
    if ($ownerProcess -ne $definition.ProcessId) { return $false }
    try {
        $health = Invoke-RestMethod 'http://127.0.0.1:8001/health' -TimeoutSec 3 -NoProxy
        $gallery = Invoke-RestMethod 'http://127.0.0.1:8001/api/gallery/?limit=1' -TimeoutSec 3 -NoProxy
        return $health.status -eq 'healthy' -and $null -ne $gallery.total
    } catch {
        return $false
    }
}

function Wait-BackendReady {
    $elapsed = [Diagnostics.Stopwatch]::StartNew()
    do {
        if (Test-BackendReady) { return }
        Start-Sleep -Milliseconds 500
    } while ($elapsed.Elapsed.TotalSeconds -lt 200)
    throw 'SCM-owned Backend did not return healthy Gallery data.'
}

function Assert-Idle {
    $backendQueue = Invoke-RestMethod 'http://127.0.0.1:8001/api/generate/queue' -TimeoutSec 6 -NoProxy
    $comfyQueue = Invoke-RestMethod 'http://127.0.0.1:8188/queue' -TimeoutSec 6 -NoProxy
    $trainer = Invoke-RestMethod 'http://127.0.0.1:8001/api/lora-train/status' -TimeoutSec 6 -NoProxy
    foreach ($queue in @($backendQueue, $comfyQueue)) {
        if ($queue.queue_running.Count -or $queue.queue_pending.Count) {
            throw 'Wait for the Backend and ComfyUI queues to drain before installing.'
        }
    }
    if ($trainer.status -ne 'idle' -or $trainer.queue.Count) {
        throw 'Wait for training to finish before installing.'
    }
}

function Assert-DurableIdle([string]$Python, [string]$DatabasePath) {
    $packageRuntime = Join-Path $PSScriptRoot 'service_runtime.py'
    $null = & $Python -I $packageRuntime check-idle-db $DatabasePath 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw 'The durable database could not be verified idle. Let download, registration and batch work finish before installing.'
    }
}

$mutex = [Threading.Mutex]::new($false, 'Global\AIDrawingWindowsReleaseInstall')
$ownsMutex = $false
try {
    try {
        $ownsMutex = $mutex.WaitOne(0)
    } catch [Threading.AbandonedMutexException] {
        $ownsMutex = $true
    }
    if (-not $ownsMutex) { throw 'A Windows release installation is already running.' }

    $packagedInstaller = Join-Path $packageRoot 'Install-WindowsRelease.ps1'
    if ([IO.Path]::GetFullPath($PSCommandPath) -ine $packagedInstaller) {
        throw 'Run the reviewed installer from the protected release-bootstrap directory under the existing service installation.'
    }
    Assert-TrustedPackagePath $installed -Directory
    Assert-TrustedPackagePath $packageRoot -Directory
    foreach ($name in @('Install-WindowsRelease.ps1', 'service_runtime.py') + $modules) {
        Assert-TrustedPackagePath (Join-Path $packageRoot $name)
    }

    foreach ($path in @($programFiles, $programData, $installed)) {
        [void](Get-PlainItem $path -Directory)
    }
    foreach ($path in @($programData, $installed)) {
        if ([IO.DriveInfo]::new([IO.Path]::GetPathRoot($path)).DriveFormat -ne 'NTFS') {
            throw 'The installed launcher and release state require NTFS.'
        }
    }
    [void](Get-PlainItem $git)
    [void](Get-PlainItem $runtime)
    $definition = Get-BackendDefinition
    $binary = Join-Path $installed "$serviceName.exe"
    if (-not $definition -or $definition.StartName -ne 'NT AUTHORITY\LocalService' -or
            $definition.PathName.Trim().Trim('"') -ne $binary) {
        throw 'The existing Windows Backend service does not match this installer.'
    }
    if ($definition.StartMode -ne 'Auto' -or
            (Get-ItemPropertyValue -LiteralPath "HKLM:\SYSTEM\CurrentControlSet\Services\$serviceName" -Name 'DelayedAutoStart') -ne 1) {
        throw 'The existing Windows Backend service is not set to delayed automatic startup.'
    }
    $python = Join-Path $installed 'python311\python.exe'
    $deploymentPath = Join-Path $installed 'deployment.json'
    [void](Get-PlainItem $python)
    [xml]$winSW = Get-Content -LiteralPath (Join-Path $installed 'AIDrawingBackend.xml') -Raw
    $arguments = '-I -u "{0}" run backend "{1}"' -f $runtime, $deploymentPath
    if ($winSW.service.id -cne $serviceName -or $winSW.service.executable -ne $python -or
            $winSW.service.arguments -ne $arguments) {
        throw 'The existing WinSW binding does not load the expected launcher.'
    }
    $deployment = Get-Content -LiteralPath $deploymentPath -Raw | ConvertFrom-Json
    if ($deployment.backend.port -ne 8001 -or $deployment.comfy.port -ne 8188) {
        throw 'The existing deployment does not use the installed production ports.'
    }
    $databaseUrl = [string]$deployment.backend.env.DATABASE_URL
    if (-not $databaseUrl.StartsWith('sqlite:///', [StringComparison]::Ordinal)) {
        throw 'The current deployment does not identify an absolute SQLite database.'
    }
    $databasePath = $databaseUrl.Substring('sqlite:///'.Length)
    if (-not [IO.Path]::IsPathFullyQualified($databasePath) -or $databasePath.Contains('?')) {
        throw 'The current deployment does not identify an absolute SQLite database.'
    }
    $databasePath = [IO.Path]::GetFullPath($databasePath)
    $checkout = [IO.Path]::GetDirectoryName($deployment.backend.cwd)
    [void](Get-PlainItem $checkout -Directory)
    $installedCommit = [IO.File]::ReadAllText((Join-Path $installed 'release-source.txt')).Trim()
    $gitCheckout = @('-c', ('safe.directory=' + $checkout.Replace('\', '/')), '-C', $checkout)
    $head = Invoke-InstallGit ($gitCheckout + @('rev-parse', '--verify', 'HEAD^{commit}'))
    $tree = Invoke-InstallGit ($gitCheckout + @('rev-parse', '--verify', 'HEAD^{tree}'))
    if ($installedCommit -cne $ExpectedCommit -or $head -cne $ExpectedCommit -or $tree -cne $ExpectedTree) {
        throw 'The installed release marker, checkout, or tree differs from the expected incumbent.'
    }
    if (-not (Test-BackendReady)) { throw 'The registered Backend must be healthy before installation.' }

    $options = [ordered]@{schema_version = 1; root = $root; git = $git;
        incumbent_commit = $ExpectedCommit; incumbent_tree = $ExpectedTree}
    if ($hasBootstrapApproval) {
        $options['bootstrap_commit'] = $BootstrapCommit
        $options['bootstrap_tree'] = $BootstrapTree
        $options['bootstrap_approval_ref'] = $BootstrapApprovalRef
    }
    $serviceRead = @{Sid = $serviceSid; Rights = 'ReadAndExecute'}
    $serviceWrite = @{Sid = $serviceSid; Rights = 'Modify'}
    $operatorRead = @{Sid = $operator; Rights = 'ReadAndExecute'}
    $moduleAccess = @($serviceRead, @{Sid = $comfySid; Rights = 'ReadAndExecute'})
    if (Test-Path -LiteralPath $bootstrap) {
        throw 'The release launcher options are already installed. Use the ordinary-account installation check or inspect existing state.'
    }

    $createdRoot = -not (Test-Path -LiteralPath $root)
    if ($createdRoot) {
        [void](New-Item -Path $root -ItemType Directory)
    } else {
        [void](Get-PlainItem $root -Directory)
        $existingAcl = Get-Acl -LiteralPath $root
        if (-not $existingAcl.AreAccessRulesProtected -or
                $existingAcl.GetOwner([Security.Principal.SecurityIdentifier]).Value -ne $admin.Value) {
            throw 'The existing release state root is not owned and protected by Administrators.'
        }
    }
    Set-ManagedAccess $root -Directory -Rules @(
        @{Sid = $serviceSid; Rights = 'ReadAndExecute'; Direct = $true},
        @{Sid = $operator; Rights = 'ReadAndExecute'; Direct = $true}
    )
    if ($createdRoot -and @(Get-ChildItem -LiteralPath $root -Force).Count) {
        throw 'The new release state directory contained unexpected files. Inspect it before continuing.'
    }
    Set-ManagedAccess (Join-Path $root 'inbox') -Directory -Rules @(
        $serviceWrite,
        @{Sid = $operator; Rights = 'ReadAndExecute,CreateFiles'; Direct = $true},
        @{Sid = $operator; Rights = 'Modify'; ChildrenOnly = $true}
    )
    Set-ManagedAccess (Join-Path $root 'status') -Directory -Rules @($serviceWrite, $operatorRead)
    foreach ($folder in @('private', 'releases')) {
        Set-ManagedAccess (Join-Path $root $folder) -Directory -Rules @($serviceWrite)
    }
    Set-ManagedAccess $source -Directory -Rules @($serviceRead, $operatorRead)
    if (-not [IO.File]::Exists((Join-Path $source 'config'))) {
        [void](Invoke-InstallGit @('init', '--bare', '--quiet', '--template=', $source))
    }
    foreach ($file in @('config', 'HEAD')) {
        [void](Get-PlainItem (Join-Path $source $file))
    }
    foreach ($folder in @('objects', 'refs')) {
        [void](Get-PlainItem (Join-Path $source $folder) -Directory)
    }
    $objectInfo = Join-Path $source 'objects\info'
    Set-ManagedAccess $objectInfo -Directory -Rules @($serviceRead, $operatorRead)
    foreach ($alternate in @('alternates', 'http-alternates')) {
        if (Test-Path -LiteralPath (Join-Path $objectInfo $alternate)) {
            throw 'The release source contains an unexpected Git object alternate.'
        }
    }
    $hooks = Join-Path $source 'hooks'
    Set-ManagedAccess $hooks -Directory -Rules @($serviceRead, $operatorRead)
    if (@(Get-ChildItem -LiteralPath $hooks -Force).Count) {
        throw 'The protected release source hooks directory must be empty.'
    }
    $bareOptions = @('-c', ('safe.directory=' + $source.Replace('\', '/')), '--git-dir', $source)
    [void](Invoke-InstallGit ($bareOptions + @('config', 'receive.autogc', 'false')))
    [void](Invoke-InstallGit ($bareOptions + @('config', 'receive.updateServerInfo', 'false')))
    [void](Invoke-InstallGit ($bareOptions + @('config', 'maintenance.auto', 'false')))
    [void](Invoke-InstallGit ($bareOptions + @('config', 'core.hooksPath', $hooks)))
    foreach ($file in @('config', 'HEAD')) {
        Set-ManagedAccess (Join-Path $source $file) -Rules @($serviceRead, $operatorRead)
    }
    foreach ($folder in @('objects', 'refs')) {
        Set-ManagedAccess (Join-Path $source $folder) -Directory -Rules @(
            $serviceRead,
            @{Sid = $operator; Rights = 'ReadAndExecute,CreateFiles,CreateDirectories'; Direct = $true},
            @{Sid = $operator; Rights = 'Modify'; ChildrenOnly = $true}
        )
    }

    $backupPath = Join-Path $installed ('service_runtime.before-windows-release-' + [guid]::NewGuid().ToString('N') + '.py')
    Set-ManagedFile $backupPath ([IO.File]::ReadAllBytes($runtime))
    Assert-Idle
    Assert-DurableIdle -Python $python -DatabasePath $databasePath
    $controller = Get-Service -Name $serviceName
    $stopRequested = $false
    $replacingRuntime = $false
    try {
        $stopRequested = $true
        $controller.Stop()
        $controller.WaitForStatus('Stopped', [TimeSpan]::FromSeconds(70))
        $remaining = @(Get-NetTCPConnection -State Listen | Where-Object LocalPort -eq 8001)
        if ($remaining.Count) { throw 'Port 8001 remains in use after the registered service stopped.' }
        Assert-DurableIdle -Python $python -DatabasePath $databasePath
        $replacingRuntime = $true
        foreach ($name in $modules) {
            $bytes = [IO.File]::ReadAllBytes((Join-Path $PSScriptRoot $name))
            Set-ManagedFile (Join-Path $installed $name) $bytes -Rules $moduleAccess
        }
        $optionsBytes = [Text.Encoding]::UTF8.GetBytes(($options | ConvertTo-Json -Compress))
        Set-ManagedFile $bootstrap $optionsBytes -Rules @($serviceRead)
        Set-ManagedFile $runtime ([IO.File]::ReadAllBytes((Join-Path $PSScriptRoot 'service_runtime.py'))) -Rules $moduleAccess
        $controller.Start()
        Wait-BackendReady
    } catch {
        $installationError = $_
        try {
            if ($stopRequested) {
                $controller.Refresh()
                if ($replacingRuntime -and $controller.Status -ne 'Stopped') { $controller.Stop() }
                $controller.Refresh()
                if ($controller.Status -eq 'StopPending') {
                    $controller.WaitForStatus('Stopped', [TimeSpan]::FromSeconds(70))
                }
                if ($controller.Status -eq 'Stopped') {
                    if (Test-Path -LiteralPath $bootstrap) {
                        $failedOptions = "$bootstrap.failed-" + [guid]::NewGuid().ToString('N')
                        [IO.File]::Move($bootstrap, $failedOptions)
                    }
                    if ($replacingRuntime) {
                        Set-ManagedFile $runtime ([IO.File]::ReadAllBytes($backupPath)) -Rules $moduleAccess
                    }
                    $controller.Start()
                    Wait-BackendReady
                } elseif ($replacingRuntime) {
                    throw 'SCM could not stop the replacement launcher.'
                }
            }
        } catch {
            throw "Installation failed and the incumbent could not be restored automatically. Launcher backup: $backupPath. Recovery error: $($_.Exception.Message)"
        }
        throw $installationError
    }

    @{state = 'awaiting_installation_check'; incumbent_commit = $ExpectedCommit;
        incumbent_tree = $ExpectedTree; next = 'Run Submit-WindowsRelease.ps1 -CheckInstallation as the ordinary operator.'} |
        ConvertTo-Json -Compress
} finally {
    if ($ownsMutex) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
