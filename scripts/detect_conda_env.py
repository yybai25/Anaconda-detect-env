#!/usr/bin/env python
"""
detect_conda_env.py - Detect the appropriate conda environment for a project.

Usage:
    python detect_conda_env.py [--project-dir /path/to/project]

Outputs JSON with:
    - detected_env: the recommended environment name (or null)
    - detection_source: which file/method detected it
    - available_envs: all conda environments on this machine
    - suggested_command: ready-to-use conda run command example
"""

import argparse
import json
import os
import re
import subprocess
import sys


def get_conda_envs():
    """Return a list of conda environment names."""
    try:
        result = subprocess.run(
            ["conda", "env", "list", "--json"],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode != 0:
            return []
        data = json.loads(result.stdout)
        envs = []
        for path in data.get("envs", []):
            name = os.path.basename(path)
            # The base env path ends with 'anaconda3' or 'miniconda3', not 'envs/name'
            if "envs" in path.replace("\\", "/"):
                envs.append(name)
            else:
                envs.append("base")
        return envs
    except (FileNotFoundError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return []


def validate_env_exists(env_name, available_envs):
    """Check if an environment name is in the available list."""
    return env_name in available_envs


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
            match = re.match(r"^name:\s*(\S+)", line)
            if match:
                return match.group(1)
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
                    break  # moved to a new section
                match = re.match(r'^env\s*=\s*["\'](.+)["\']', line)
                if match:
                    return match.group(1)
    return None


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
    available_envs = get_conda_envs()

    detected_env = None
    detection_source = None

    # Priority 1: .claude/conda-env
    env = detect_from_claude_config(project_dir)
    if env:
        detected_env = env
        detection_source = ".claude/conda-env"

    # Priority 2: environment.yml
    if not detected_env:
        env = detect_from_environment_yml(project_dir)
        if env:
            detected_env = env
            detection_source = "environment.yml"

    # Priority 3: pyproject.toml
    if not detected_env:
        env = detect_from_pyproject_toml(project_dir)
        if env:
            detected_env = env
            detection_source = "pyproject.toml"

    # Priority 4: auto-select if only one non-base env
    if not detected_env:
        non_base = [e for e in available_envs if e != "base"]
        if len(non_base) == 1:
            detected_env = non_base[0]
            detection_source = "auto (only one non-base environment)"

    # Warn if detected env doesn't exist
    env_exists = detected_env and validate_env_exists(detected_env, available_envs)
    warning = None
    if detected_env and not env_exists:
        warning = f"Environment '{detected_env}' was detected but not found in conda env list. It may need to be created."

    suggested_command = (
        f"conda run -n {detected_env} python script.py"
        if detected_env else None
    )

    output = {
        "detected_env": detected_env,
        "detection_source": detection_source,
        "env_exists": env_exists,
        "available_envs": available_envs,
        "suggested_command": suggested_command,
        "project_dir": project_dir,
    }
    if warning:
        output["warning"] = warning

    print(json.dumps(output, indent=2, ensure_ascii=False))

    # Exit code: 0 if env found and exists, 1 otherwise
    sys.exit(0 if env_exists else 1)


if __name__ == "__main__":
    main()
