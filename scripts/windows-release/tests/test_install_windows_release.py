import shutil
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.skipif(sys.platform != "win32", reason="Requires Windows file replacement and ACLs")
def test_installer_replaces_existing_managed_file_with_requested_access(tmp_path):
    pwsh = shutil.which("pwsh.exe")
    if pwsh is None:
        pytest.skip("Requires PowerShell 7")

    installer = Path(__file__).resolve().parents[1] / "Install-WindowsRelease.ps1"
    check = tmp_path / "check-replacement.ps1"
    check.write_text(
        """
param([string]$Installer, [string]$Scratch)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$tokens = $parseErrors = $null
$source = [Management.Automation.Language.Parser]::ParseFile(
    $Installer, [ref]$tokens, [ref]$parseErrors)
if ($parseErrors.Count) { throw ($parseErrors -join ' / ') }

# Exercise the installer file operations without running its service setup.
foreach ($name in @('Get-PlainItem', 'Set-ManagedAccess', 'Set-ManagedFile')) {
    $function = $source.Find({
        param($node)
        $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -ceq $name
    }, $false)
    Invoke-Expression $function.Extent.Text
}

# Write only the modified ACL sections so this scratch test can run without
# the installer process's audit privilege.
function Set-Acl([string]$LiteralPath, [Security.AccessControl.FileSecurity]$AclObject) {
    [IO.FileSystemAclExtensions]::SetAccessControl([IO.FileInfo]::new($LiteralPath), $AclObject)
}

$installed = $Scratch
$admin = [Security.Principal.WindowsIdentity]::GetCurrent().User
$system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$reader = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-545')
$rules = @(@{ Sid = $reader; Rights = 'ReadAndExecute'; Direct = $true; ChildrenOnly = $false })
$target = Join-Path $Scratch 'service_runtime.py'
Set-ManagedFile $target ([Text.Encoding]::UTF8.GetBytes('incumbent'))
Set-ManagedFile $target ([Text.Encoding]::UTF8.GetBytes('candidate')) -Rules $rules

if ([IO.File]::ReadAllText($target) -cne 'candidate') { throw 'The replacement was not published.' }
$acl = Get-Acl -LiteralPath $target
if (-not $acl.AreAccessRulesProtected -or
    $acl.GetOwner([Security.Principal.SecurityIdentifier]).Value -ne $admin.Value) {
    throw 'The installed file lost its protected ACL or owner.'
}
$access = @{}
foreach ($rule in $acl.GetAccessRules($true, $false, [Security.Principal.SecurityIdentifier])) {
    if ($rule.AccessControlType -ne 'Allow') { throw 'Unexpected access rule.' }
    $access[$rule.IdentityReference.Value] = $rule.FileSystemRights
}
$full = [Security.AccessControl.FileSystemRights]::FullControl
$read = [Security.AccessControl.FileSystemRights]'ReadAndExecute,Synchronize'
if ($access.Count -ne 3 -or $access[$admin.Value] -ne $full -or
    $access[$system.Value] -ne $full -or $access[$reader.Value] -ne $read) {
    throw 'The replacement ACL does not match installer policy.'
}
if (Get-ChildItem -LiteralPath $Scratch -Filter '.release-install-*' -Force) {
    throw 'The installer left a temporary replacement file.'
}
""",
        encoding="utf-8",
    )
    result = subprocess.run(
        [pwsh, "-NoProfile", "-NonInteractive", "-File", str(check), str(installer), str(tmp_path)],
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0, (result.stdout + result.stderr).decode("utf-8", errors="replace")
