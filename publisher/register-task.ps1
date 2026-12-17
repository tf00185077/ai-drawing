# Retired Windows scheduler. Use the project Skill and Codex task in publisher/README.md.
[CmdletBinding(SupportsShouldProcess, DefaultParameterSetName = 'Password')]
param(
    [Parameter(Mandatory)] [string] $SourceRoot,
    [Parameter(Mandatory)] [string] $PythonPath,
    [Parameter(Mandatory)] [string] $ConfigPath,
    [Parameter(Mandatory)] [string] $ProfileUser,
    [Parameter(ParameterSetName = 'Password')] [PSCredential] $Credential,
    [Parameter(Mandatory, ParameterSetName = 'Interactive')] [switch] $InteractiveOnly,
    [ValidatePattern('^[a-zA-Z0-9-]+$')] [string] $TaskName = 'ai-drawing-patreon-publisher',
    [switch] $PrintDefinition
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-LocalPath([string] $Path, [string] $Kind) {
    if ($Path -notmatch '^[a-zA-Z]:[\\/]') {
        throw 'Use absolute paths on a local Windows drive.'
    }
    $resolved = (Resolve-Path -LiteralPath $Path).ProviderPath
    if (-not (Test-Path -LiteralPath $resolved -PathType $Kind)) {
        throw "Expected a local $Kind path."
    }
    return $resolved
}

$source = Get-LocalPath $SourceRoot Container
$python = Get-LocalPath $PythonPath Leaf
$privateConfig = Get-LocalPath $ConfigPath Leaf
$sourcePrefix = $source.TrimEnd('\', '/') + '\'
if ($privateConfig.StartsWith($sourcePrefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Keep the private publisher configuration outside the source checkout.'
}
if (-not (Test-Path -LiteralPath (Join-Path $source 'publisher\patreon\run.py') -PathType Leaf)) {
    throw 'Use the absolute path to the accepted publisher source.'
}

$account = [Security.Principal.NTAccount]::new($ProfileUser)
$sid = $account.Translate([Security.Principal.SecurityIdentifier]).Value
$principalType = if ($InteractiveOnly) { 'InteractiveToken' } else { 'Password' }
$start = (Get-Date).AddMinutes(1).ToString('yyyy-MM-ddTHH:mm:ss')
$command = [Security.SecurityElement]::Escape($python)
$workingDirectory = [Security.SecurityElement]::Escape($source)
$arguments = [Security.SecurityElement]::Escape(
    ('-E -s -m publisher.patreon.run --config "{0}"' -f $privateConfig)
)

# Without a Duration, the time trigger repeats indefinitely.
$definition = @"
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Triggers>
    <TimeTrigger>
      <Repetition><Interval>PT15M</Interval></Repetition>
      <StartBoundary>$start</StartBoundary>
      <Enabled>true</Enabled>
    </TimeTrigger>
  </Triggers>
  <Principals>
    <Principal id="Publisher">
      <UserId>$sid</UserId>
      <LogonType>$principalType</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT35M</ExecutionTimeLimit>
  </Settings>
  <Actions Context="Publisher">
    <Exec>
      <Command>$command</Command>
      <Arguments>$arguments</Arguments>
      <WorkingDirectory>$workingDirectory</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"@

if ($PrintDefinition) {
    $definition
    return
}

if ($PSCmdlet.ShouldProcess($TaskName, 'Register Patreon publisher scheduled task')) {
    if ($InteractiveOnly) {
        Register-ScheduledTask -TaskName $TaskName -Xml $definition
        return
    }
    if (-not $Credential) {
        throw 'Pass a PSCredential for the Windows account that owns the Chrome profile.'
    }
    $credentialAccount = [Security.Principal.NTAccount]::new($Credential.UserName)
    if ($credentialAccount.Translate([Security.Principal.SecurityIdentifier]).Value -ne $sid) {
        throw 'Use the Windows credentials of the Chrome profile owner.'
    }
    Register-ScheduledTask -TaskName $TaskName -Xml $definition -User $ProfileUser -Password $Credential.GetNetworkCredential().Password
}
