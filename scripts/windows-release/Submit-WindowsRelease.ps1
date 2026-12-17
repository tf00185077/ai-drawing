#requires -Version 7.0
[CmdletBinding(DefaultParameterSetName = 'Release')]
param(
    [Parameter(Mandatory, ParameterSetName = 'Release')]
    [Parameter(Mandatory, ParameterSetName = 'Bootstrap')]
    [Parameter(Mandatory, ParameterSetName = 'Export')]
    [Parameter(Mandatory, ParameterSetName = 'Decision')]
    [ValidatePattern('\A[0-9a-f]{40}\z', Options = 'None')]
    [string]$Expected,

    [Parameter(Mandatory, ParameterSetName = 'Release')]
    [Parameter(Mandatory, ParameterSetName = 'Bootstrap')]
    [Parameter(Mandatory, ParameterSetName = 'Decision')]
    [ValidatePattern('\A[0-9a-f]{40}\z', Options = 'None')]
    [string]$Commit,

    [Parameter(Mandatory, ParameterSetName = 'Release')]
    [Parameter(Mandatory, ParameterSetName = 'Bootstrap')]
    [ValidatePattern('\A[0-9a-f]{40}\z', Options = 'None')]
    [string]$Tree,

    [Parameter(Mandatory, ParameterSetName = 'Release')]
    [Parameter(Mandatory, ParameterSetName = 'Bootstrap')]
    [Parameter(Mandatory, ParameterSetName = 'Decision')]
    [ValidatePattern('\A[^\p{Cc}]{1,256}\z')]
    [string]$ApprovalRef,

    [Parameter(Mandatory, ParameterSetName = 'Decision')]
    [ValidateSet('drain', 'load', 'check', 'select', 'recheck', 'open', 'ack', 'repair', 'rollback', 'cancel')]
    [string]$Decision,

    [Parameter(Mandatory, ParameterSetName = 'Decision')]
    [guid]$ActivationId,

    [Parameter(Mandatory, ParameterSetName = 'Decision')]
    [guid]$Epoch,

    [Parameter(Mandatory, ParameterSetName = 'Decision')]
    [guid]$Challenge,

    [Parameter(Mandatory, ParameterSetName = 'Decision')]
    [ValidateSet('staged', 'draining', 'drained', 'loaded', 'blocked', 'checked', 'selected', 'open', 'partial')]
    [string]$Stage,

    [Parameter(ParameterSetName = 'Decision')]
    [ValidatePattern('\A[a-z][a-z0-9_]{0,63}\z', Options = 'None')]
    [string[]]$Capabilities = @(),

    [Parameter(Mandatory, ParameterSetName = 'Release')]
    [ValidatePattern('\A[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\z', Options = 'None')]
    [string]$ExportId,

    [Parameter(ParameterSetName = 'Release')]
    [ValidatePattern('\A(?=.{1,64}\z)[a-z][a-z0-9]*(?:-[a-z0-9]+)*-v[1-9][0-9]*\z', Options = 'None')]
    [string]$MigrationId,

    [Parameter(Mandatory, ParameterSetName = 'Bootstrap')]
    [switch]$Bootstrap,

    [Parameter(Mandatory, ParameterSetName = 'Probe')]
    [switch]$CheckInstallation,

    [Parameter(Mandatory, ParameterSetName = 'Export')]
    [switch]$ExportRecipes,

    [Parameter(Mandatory, ParameterSetName = 'Status')]
    [switch]$Status,

    [Parameter(Mandatory, ParameterSetName = 'Current')]
    [switch]$Current,

    [Parameter(ParameterSetName = 'Release')]
    [Parameter(ParameterSetName = 'Bootstrap')]
    [Parameter(ParameterSetName = 'Probe')]
    [string]$Checkout = (Get-Location).Path,

    [Parameter(ParameterSetName = 'Release')]
    [Parameter(ParameterSetName = 'Bootstrap')]
    [Parameter(ParameterSetName = 'Probe')]
    [Parameter(ParameterSetName = 'Export')]
    [Parameter(ParameterSetName = 'Decision')]
    [Parameter(Mandatory, ParameterSetName = 'Status')]
    [ValidatePattern('\A[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\z', Options = 'None')]
    [string]$RequestId = [guid]::NewGuid().ToString('D')
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$programFiles = [Environment]::GetFolderPath('ProgramFiles')
$root = Join-Path ([Environment]::GetFolderPath('CommonApplicationData')) 'AI-Drawing-WindowsRelease'
$git = Join-Path $programFiles 'Git\cmd\git.exe'
$bare = Join-Path $root 'source.git'
$inbox = Join-Path $root 'inbox'

if ($Current) {
    $activePath = Join-Path $root 'status\active.json'
    if ([IO.File]::Exists($activePath)) {
        [IO.File]::ReadAllText($activePath)
    } else {
        @{state = 'not_found'} | ConvertTo-Json -Compress
    }
    return
}

$requestPath = Join-Path $inbox "$RequestId.json"
$statusPath = Join-Path $root "status\$RequestId.json"

function Get-RequestStatus {
    if ([IO.File]::Exists($statusPath)) {
        return [IO.File]::ReadAllText($statusPath)
    }
    if ([IO.File]::Exists($requestPath)) {
        return @{request_id = $RequestId; state = 'queued'} | ConvertTo-Json -Compress
    }
    return $null
}

$existing = Get-RequestStatus
if ($null -ne $existing) {
    $existing
    return
}
if ($Status) {
    @{request_id = $RequestId; state = 'not_found'} | ConvertTo-Json -Compress
    return
}
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
if ($principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Submit requests from the ordinary operator account in an unelevated PowerShell.'
}
if (-not [IO.Directory]::Exists($inbox)) {
    throw 'Install the Windows release launcher before submitting requests.'
}

$request = [ordered]@{schema_version = 1; request_id = $RequestId}
if ($Decision) {
    if (($Decision -eq 'select' -and !$Capabilities.Count) -or
        ($Decision -notin 'select', 'recheck' -and $Capabilities.Count)) {
        throw 'Specify capabilities for selection or optionally for recheck.'
    }
    if ([string]::IsNullOrWhiteSpace($ApprovalRef) -or $ApprovalRef -cne $ApprovalRef.Trim()) {
        throw 'Supply the deployment approval reference for this command. Routine steps share one owner approval.'
    }
    $request['action'] = 'decision'
    $request['expected'] = $Expected
    $request['commit'] = $Commit
    $request['approval_ref'] = $ApprovalRef
    $request['decision'] = [ordered]@{
        action = $Decision.ToLowerInvariant()
        activation_id = $ActivationId.ToString('D')
        epoch = $Epoch.ToString('D')
        stage = $Stage.ToLowerInvariant()
        challenge = $Challenge.ToString('D')
        capabilities = $Capabilities
    }
} elseif ($ExportRecipes) {
    $request['action'] = 'export-recipes'
    $request['expected'] = $Expected
} else {
    if (-not [IO.File]::Exists($git) -or -not [IO.Directory]::Exists($bare)) {
        throw 'The installed Git release source is unavailable.'
    }
    if ($CheckInstallation) {
        $marker = Join-Path $programFiles 'AI Drawing Services\release-source.txt'
        $Expected = [IO.File]::ReadAllText($marker).Trim()
        if ($Expected -cnotmatch '\A[0-9a-f]{40}\z') {
            throw 'The installed release marker does not contain an exact Git commit.'
        }
        $Commit = $Expected
    } else {
        if ([string]::IsNullOrWhiteSpace($ApprovalRef) -or $ApprovalRef -cne $ApprovalRef.Trim()) {
            throw 'Supply a reference to the recorded owner approval without surrounding whitespace.'
        }
        if ($Commit -ceq $Expected) {
            throw 'The release commit already matches the expected running commit.'
        }
    }

    $repo = (Resolve-Path -LiteralPath $Checkout).Path
    $bareGit = $bare.Replace('\', '/')
    $gitOptions = @('-c', ('safe.directory=' + $repo.Replace('\', '/')),
        '-c', "safe.directory=$bareGit", '-C', $repo)
    $shallow = & $git @gitOptions rev-parse --is-shallow-repository
    if ($LASTEXITCODE -ne 0 -or $shallow -cne 'false') {
        throw 'Publish the release from a checkout with complete Git history.'
    }
    if ($PSCmdlet.ParameterSetName -eq 'Release' -and
        [IO.File]::Exists((Join-Path $root 'status\unified.json'))) {
        & $git @gitOptions fetch --no-tags --no-recurse-submodules origin refs/heads/main:refs/remotes/origin/main
        if ($LASTEXITCODE -ne 0) { throw 'Unable to refresh origin/main after approval.' }
        $tip = & $git @gitOptions rev-parse --verify 'refs/remotes/origin/main^{commit}'
        if ($LASTEXITCODE -ne 0 -or $tip -cne $Commit) {
            throw 'The current origin/main differs from the requested commit. Review its scope before submission.'
        }
    }
    $actualCommit = & $git @gitOptions rev-parse --verify "$Commit^{commit}"
    if ($LASTEXITCODE -ne 0 -or $actualCommit -cne $Commit) {
        throw 'The checkout does not contain the requested exact commit.'
    }
    $actualTree = & $git @gitOptions rev-parse --verify "$Commit^{tree}"
    if ($LASTEXITCODE -ne 0 -or $actualTree -cnotmatch '\A[0-9a-f]{40}\z') {
        throw 'Could not resolve the commit tree.'
    }
    if (-not $CheckInstallation -and $actualTree -cne $Tree) {
        throw 'The commit tree differs from the approved tree. Nothing was published.'
    }

    if ($PSBoundParameters.ContainsKey('MigrationId')) {
        $path = "scripts/windows-release/migrations/$MigrationId.json"
        $entry = & $git @gitOptions ls-tree $actualTree -- $path
        if ($LASTEXITCODE -ne 0 -or !$entry -or $entry -cnotmatch '\A100644 blob [0-9a-f]{40}\t') {
            throw 'This Git tree has no regular migration definition for the requested ID.'
        }
    }
    & $git @gitOptions push --no-verify --quiet -- $bareGit "${Commit}:refs/releases/$Commit"
    if ($LASTEXITCODE -ne 0) {
        throw 'Git could not publish the exact commit to the installed release source.'
    }
    $request['action'] = if ($CheckInstallation) { 'probe' } elseif ($Bootstrap) { 'bootstrap' } else { 'release' }
    $request['expected'] = $Expected
    $request['commit'] = $Commit
    $request['tree'] = $actualTree
    if (-not $CheckInstallation) {
        $request['approval_ref'] = $ApprovalRef
    }
    if ($PSCmdlet.ParameterSetName -eq 'Release') {
        $request['export_id'] = $ExportId
        if ($PSBoundParameters.ContainsKey('MigrationId')) {
            $request['migration_id'] = $MigrationId
        }
    }
}

$temp = Join-Path $inbox ('.' + [guid]::NewGuid().ToString('N') + '.tmp')
try {
    $bytes = [Text.Encoding]::UTF8.GetBytes(($request | ConvertTo-Json -Compress -Depth 4))
    $stream = [IO.FileStream]::new($temp, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
    try {
        $stream.Write($bytes, 0, $bytes.Length)
        $stream.Flush($true)
    } finally {
        $stream.Dispose()
    }
    [IO.File]::Move($temp, $requestPath)
} catch [IO.IOException] {
    $existing = Get-RequestStatus
    if ($null -eq $existing) { throw }
    $existing
    return
} finally {
    [IO.File]::Delete($temp)
}
@{request_id = $RequestId; state = 'queued'; action = $request.action} | ConvertTo-Json -Compress
