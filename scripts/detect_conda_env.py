#!/usr/bin/env python
"""
detect_conda_env.py - Detect the appropriate conda environment for a project.

Usage:
    python detect_conda_env.py [--project-dir /path/to/project]

Outputs JSON with:
    - detected_env: the recommended environment name (or null)
    - detection_source: which file/method detected it
    - env_exists: whether the detected environment actually exists
    - available_envs: all conda environments on this machine
    - conda_executable: the conda-like tool found (full path or name)
    - platform: operating system (Windows / Linux / Darwin)
    - shell: detected shell type (cmd / powershell / git-bash / bash / zsh / fish / wsl-bash)
    - suggested_command: ready-to-use conda run command example
    - activate_command: fallback shell-activation command (for old conda without 'run')
    - suggested_fix: how to fix a missing environment (if applicable)
"""

import argparse
import configparser
import json
import os
import platform
import re
import shutil
import subprocess
import sys


# ---------------------------------------------------------------------------
# Platform / shell detection
# ---------------------------------------------------------------------------

def get_current_platform():
    """Return 'Windows', 'Linux', or 'Darwin'."""
    return platform.system()


def detect_shell(current_platform):
    """
    Detect the active shell type.

    Returns one of:
        wsl-bash   – Windows Subsystem for Linux
        powershell – Windows PowerShell / pwsh
        git-bash   – Git Bash / MSYS2 on Windows
        cmd        – Windows CMD
        zsh        – macOS / Linux zsh
        fish       – fish shell
        bash       – generic bash (default Unix fallback)
    """
    if current_platform == "Windows":
        # WSL detection (Linux kernel running under Windows)
        try:
            release = platform.uname().release.lower()
            if "microsoft" in release:
                return "wsl-bash"
        except Exception:
            pass

        # PowerShell exposes PSModulePath; pwsh sets it too
        if os.environ.get("PSModulePath"):
            return "powershell"

        # Git Bash / MSYS2 set MSYSTEM (MINGW64, MSYS, etc.)
        if os.environ.get("MSYSTEM"):
            return "git-bash"

        return "cmd"

    # Unix-like
    shell_path = os.environ.get("SHELL", "")
    if "zsh" in shell_path:
        return "zsh"
    if "fish" in shell_path:
        return "fish"
    return "bash"


# ---------------------------------------------------------------------------
# Executable detection
# ---------------------------------------------------------------------------

def _candidate_paths(current_platform):
    """
    Return common installation paths per tool per platform.
    Used as a fallback when the tool is not on PATH.
    """
    home = os.path.expanduser("~")

    if current_platform == "Windows":
        appdata = os.environ.get("LOCALAPPDATA", os.path.join(home, "AppData", "Local"))
        programdata = os.environ.get("ProgramData", r"C:\ProgramData")
        return {
            "micromamba": [
                os.path.join(appdata, "micromamba", "micromamba.exe"),
                os.path.join(home, "micromamba", "micromamba.exe"),
            ],
            "mamba": [
                os.path.join(home, "miniforge3", "Scripts", "mamba.exe"),
                os.path.join(home, "mambaforge", "Scripts", "mamba.exe"),
                os.path.join(programdata, "miniforge3", "Scripts", "mamba.exe"),
                os.path.join(programdata, "mambaforge", "Scripts", "mamba.exe"),
            ],
            "conda": [
                os.path.join(home, "anaconda3", "Scripts", "conda.exe"),
                os.path.join(home, "miniconda3", "Scripts", "conda.exe"),
                os.path.join(home, "miniforge3", "Scripts", "conda.exe"),
                os.path.join(programdata, "anaconda3", "Scripts", "conda.exe"),
                os.path.join(programdata, "miniconda3", "Scripts", "conda.exe"),
                os.path.join(programdata, "miniforge3", "Scripts", "conda.exe"),
            ],
        }

    if current_platform == "Darwin":
        return {
            "micromamba": [
                os.path.join(home, "micromamba", "bin", "micromamba"),
                "/opt/homebrew/bin/micromamba",
                "/usr/local/bin/micromamba",
            ],
            "mamba": [
                os.path.join(home, "miniforge3", "bin", "mamba"),
                os.path.join(home, "mambaforge", "bin", "mamba"),
                "/opt/homebrew/miniforge3/bin/mamba",
                "/opt/homebrew/mambaforge/bin/mamba",
                "/opt/miniforge3/bin/mamba",
            ],
            "conda": [
                os.path.join(home, "anaconda3", "bin", "conda"),
                os.path.join(home, "miniconda3", "bin", "conda"),
                os.path.join(home, "miniforge3", "bin", "conda"),
                "/opt/homebrew/anaconda3/bin/conda",
                "/opt/homebrew/miniconda3/bin/conda",
                "/opt/homebrew/miniforge3/bin/conda",
                "/opt/anaconda3/bin/conda",
                "/opt/miniconda3/bin/conda",
            ],
        }

    # Linux
    return {
        "micromamba": [
            os.path.join(home, ".local", "bin", "micromamba"),
            os.path.join(home, "micromamba", "bin", "micromamba"),
            "/usr/local/bin/micromamba",
        ],
        "mamba": [
            os.path.join(home, "miniforge3", "bin", "mamba"),
            os.path.join(home, "mambaforge", "bin", "mamba"),
            "/opt/conda/bin/mamba",
            "/opt/miniforge3/bin/mamba",
        ],
        "conda": [
            os.path.join(home, "anaconda3", "bin", "conda"),
            os.path.join(home, "miniconda3", "bin", "conda"),
            os.path.join(home, "miniforge3", "bin", "conda"),
            "/opt/conda/bin/conda",
            "/opt/anaconda3/bin/conda",
            "/opt/miniconda3/bin/conda",
            "/usr/local/conda/bin/conda",
        ],
    }


def detect_conda_executable(current_platform):
    """
    Find the best available conda-like tool: micromamba > mamba > conda.
    First checks PATH; then falls back to common installation paths.
    Returns the executable name (if on PATH) or its full path.
    """
    candidates = _candidate_paths(current_platform)

    for exe in ["micromamba", "mamba", "conda"]:
        if shutil.which(exe):
            return exe
        for full_path in candidates.get(exe, []):
            if os.path.isfile(full_path):
                return full_path

    return "conda"  # last resort — will fail with a clear error


# ---------------------------------------------------------------------------
# Environment listing
# ---------------------------------------------------------------------------

def get_conda_envs(conda_exe):
    """Return a list of conda environment names available on this machine."""
    try:
        result = subprocess.run(
            [conda_exe, "env", "list", "--json"],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode != 0:
            return []
        data = json.loads(result.stdout)
        envs = []
        for path in data.get("envs", []):
            # Normalise to forward slashes for uniform comparison
            norm = path.replace("\\", "/")
            if "/envs/" in norm:
                envs.append(os.path.basename(path))
            else:
                envs.append("base")
        return envs
    except (FileNotFoundError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return []


def validate_env_exists(env_name, available_envs):
    return env_name in available_envs


# ---------------------------------------------------------------------------
# Configuration-file detectors
# ---------------------------------------------------------------------------

def detect_from_claude_config(project_dir):
    """Check .claude/conda-env file."""
    config_path = os.path.join(project_dir, ".claude", "conda-env")
    if os.path.isfile(config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    return line
    return None


def detect_from_environment_yml(project_dir):
    """Parse environment.yml for the name: field."""
    yml_path = os.path.join(project_dir, "environment.yml")
    if not os.path.isfile(yml_path):
        return None
    with open(yml_path, "r", encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^name:\s*(\S+)", line)
            if m:
                return m.group(1)
    return None


def detect_from_conda_lock(project_dir):
    """Parse conda-lock.yml for the environment name."""
    lock_path = os.path.join(project_dir, "conda-lock.yml")
    if not os.path.isfile(lock_path):
        return None
    with open(lock_path, "r", encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^name:\s*(\S+)", line)
            if m:
                return m.group(1)
    return None


def detect_from_pyproject_toml(project_dir):
    """Check pyproject.toml for [tool.conda] env setting."""
    toml_path = os.path.join(project_dir, "pyproject.toml")
    if not os.path.isfile(toml_path):
        return None
    in_conda_section = False
    with open(toml_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line == "[tool.conda]":
                in_conda_section = True
                continue
            if in_conda_section:
                if line.startswith("["):
                    break
                m = re.match(r'^env\s*=\s*["\'](.+)["\']', line)
                if m:
                    return m.group(1)
    return None


def detect_from_setup_cfg(project_dir):
    """Check setup.cfg for [tool:conda] env setting."""
    cfg_path = os.path.join(project_dir, "setup.cfg")
    if not os.path.isfile(cfg_path):
        return None
    try:
        config = configparser.ConfigParser()
        config.read(cfg_path, encoding="utf-8")
        if config.has_option("tool:conda", "env"):
            return config.get("tool:conda", "env").strip()
    except Exception:
        pass
    return None


def detect_from_python_version(project_dir, available_envs):
    """
    Read .python-version (pyenv style) and try to match a conda env by name.
    Matches: exact version string, py311, python311, *-3.11, *_3.11.
    """
    pv_path = os.path.join(project_dir, ".python-version")
    if not os.path.isfile(pv_path):
        return None
    with open(pv_path, "r", encoding="utf-8") as f:
        version = f.read().strip()
    if not version:
        return None
    compact = version.replace(".", "")
    for env in available_envs:
        if env in (version, f"py{compact}", f"python{compact}"):
            return env
        if env.endswith(f"-{version}") or env.endswith(f"_{version}"):
            return env
    return None


# ---------------------------------------------------------------------------
# Command builders
# ---------------------------------------------------------------------------

def build_run_command(conda_exe, env_name, current_platform):
    """
    Build the appropriate `conda run` command for the current platform.
    On Windows, --no-capture-output is required for real-time stdout/stderr.
    """
    if not env_name:
        return None
    base = f"{conda_exe} run -n {env_name}"
    if current_platform == "Windows":
        return f"{base} --no-capture-output python script.py"
    return f"{base} python script.py"


def build_activate_command(conda_exe, env_name, current_platform, shell):
    """
    Build a shell-activation fallback for older conda versions that lack `run`.
    This is only a fallback — prefer `conda run` whenever available.
    """
    if not env_name:
        return None
    if current_platform == "Windows":
        if shell == "powershell":
            return f"conda activate {env_name}  # then run: python script.py"
        if shell == "git-bash":
            return f"source activate {env_name} && python script.py"
        # cmd
        return f"conda activate {env_name} && python script.py"
    # Unix-like (bash, zsh, wsl-bash)
    if shell == "fish":
        return f"conda activate {env_name}; and python script.py"
    return f"source activate {env_name} && python script.py"


def get_suggested_fix(detected_env, env_exists, project_dir, conda_exe):
    """Return an actionable fix command when the environment is missing."""
    if env_exists:
        return None
    if not detected_env:
        return (
            f"No environment detected. Run `{conda_exe} env list` to see available "
            f"environments, or create one with `{conda_exe} create -n myenv python=3.11`"
        )
    yml_path = os.path.join(project_dir, "environment.yml")
    if os.path.isfile(yml_path):
        return (
            f"Environment '{detected_env}' not found. "
            f"Create it from environment.yml: `{conda_exe} env create -f environment.yml`"
        )
    return (
        f"Environment '{detected_env}' not found. "
        f"Create it with: `{conda_exe} create -n {detected_env} python=3.11`"
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Detect the conda environment for a project."
    )
    parser.add_argument(
        "--project-dir",
        default=os.getcwd(),
        help="Path to the project directory (default: current directory)"
    )
    args = parser.parse_args()

    project_dir = os.path.abspath(args.project_dir)
    current_platform = get_current_platform()
    shell = detect_shell(current_platform)
    conda_exe = detect_conda_executable(current_platform)
    available_envs = get_conda_envs(conda_exe)

    detected_env = None
    detection_source = None

    # Priority 1: .claude/conda-env
    env = detect_from_claude_config(project_dir)
    if env:
        detected_env, detection_source = env, ".claude/conda-env"

    # Priority 2: environment.yml
    if not detected_env:
        env = detect_from_environment_yml(project_dir)
        if env:
            detected_env, detection_source = env, "environment.yml"

    # Priority 3: conda-lock.yml
    if not detected_env:
        env = detect_from_conda_lock(project_dir)
        if env:
            detected_env, detection_source = env, "conda-lock.yml"

    # Priority 4: pyproject.toml
    if not detected_env:
        env = detect_from_pyproject_toml(project_dir)
        if env:
            detected_env, detection_source = env, "pyproject.toml"

    # Priority 5: setup.cfg
    if not detected_env:
        env = detect_from_setup_cfg(project_dir)
        if env:
            detected_env, detection_source = env, "setup.cfg"

    # Priority 6: .python-version (best-effort name match)
    if not detected_env:
        env = detect_from_python_version(project_dir, available_envs)
        if env:
            detected_env, detection_source = env, ".python-version"

    # Priority 7: auto-select if only one non-base env exists
    if not detected_env:
        non_base = [e for e in available_envs if e != "base"]
        if len(non_base) == 1:
            detected_env = non_base[0]
            detection_source = "auto (only one non-base environment)"

    env_exists = bool(detected_env and validate_env_exists(detected_env, available_envs))

    warning = None
    if detected_env and not env_exists:
        warning = f"Environment '{detected_env}' was detected but not found in conda env list."

    output = {
        "detected_env": detected_env,
        "detection_source": detection_source,
        "env_exists": env_exists,
        "available_envs": available_envs,
        "conda_executable": conda_exe,
        "platform": current_platform,
        "shell": shell,
        "suggested_command": build_run_command(conda_exe, detected_env, current_platform),
        "activate_command": build_activate_command(conda_exe, detected_env, current_platform, shell),
        "project_dir": project_dir,
    }
    if warning:
        output["warning"] = warning
    suggested_fix = get_suggested_fix(detected_env, env_exists, project_dir, conda_exe)
    if suggested_fix:
        output["suggested_fix"] = suggested_fix

    print(json.dumps(output, indent=2, ensure_ascii=False))
    sys.exit(0 if env_exists else 1)


if __name__ == "__main__":
    main()
