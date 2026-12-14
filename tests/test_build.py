import os
import shutil
import subprocess
from pathlib import Path


def test_repeated_build_asset_copy_updates_files_without_nesting(tmp_path):
    shell = shutil.which("pwsh") or shutil.which("powershell")
    assert shell, "PowerShell is required to test the Windows build script."
    for folder in ("samples\\output", "templates\\images", "templates\\configs", "dist"):
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / "samples" / "output" / "private.png").write_bytes(b"generated certificate")
    files = (
        "samples\\attendees.csv", "templates\\catalog.json",
        "templates\\images\\canva_template.png", "templates\\configs\\canva_template.json", "README.md",
    )
    script = Path(__file__).resolve().parents[1] / "build.ps1"
    # Execute the real asset commands without installing packages or building an EXE.
    command = """
        $ErrorActionPreference = 'Stop'
        $ast = [System.Management.Automation.Language.Parser]::ParseFile(
            $env:CERTGEN_BUILD_SCRIPT, [ref]$null, [ref]$null)
        $commands = $ast.FindAll({
            param($node)
            $node -is [System.Management.Automation.Language.CommandAst] -and
                $node.GetCommandName() -in @('New-Item', 'Copy-Item')
        }, $true)
        foreach ($item in $commands) {
            & ([scriptblock]::Create($item.Extent.Text)) | Out-Null
        }
    """
    for version in ("first build", "updated build"):
        for name in files:
            (tmp_path / name).write_text(version, encoding="utf-8")
        result = subprocess.run(
            [shell, "-NoProfile", "-NonInteractive", "-Command", command],
            cwd=tmp_path,
            env={**os.environ, "CERTGEN_BUILD_SCRIPT": str(script)},
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert result.returncode == 0, result.stderr
        for name in files:
            assert (tmp_path / "dist" / name).read_text(encoding="utf-8") == version
    assert not (tmp_path / "dist" / "samples" / "samples").exists()
    assert not (tmp_path / "dist" / "templates" / "templates").exists()
    assert not (tmp_path / "dist" / "samples" / "output").exists()
