---
name: anaconda
description: Helps Claude determine and use the correct Anaconda/conda virtual environment when executing Python files, with automatic detection from project configuration files.
license: Proprietary
---

# Anaconda / Conda Environment Skill

## Overview

This skill helps Claude automatically detect and use the correct conda virtual environment when executing Python files. Instead of guessing or using the base environment, Claude follows a priority-based detection algorithm to find the right environment for each project, then runs Python using `conda run` for safe, non-interactive execution.

## When to Use This Skill

This skill should be activated whenever:
- You need to run or execute a Python file (`python script.py`, `python -m module`, etc.)
- The user asks about conda environments or virtual environments
- A Python script fails with import errors that suggest the wrong environment is active
- The user mentions Anaconda, Miniconda, or conda in the context of running code
- You are asked to install packages or check Python version in a project

## Environment Detection Algorithm

Before executing any Python file, follow this detection order and **stop at the first match**:

### Priority 1: `.claude/conda-env` file (Highest Priority)

Check if `{project_dir}/.claude/conda-env` exists.

```bash
# Read the file — it contains just the environment name
cat .claude/conda-env
# Example output: myenv
```

If found, use the environment name from this file. This is the explicit, project-level override.

### Priority 2: `environment.yml`

Check if `{project_dir}/environment.yml` exists and parse the `name:` field.

```yaml
# environment.yml
name: myenv        # <-- use this as the environment name
channels:
  - defaults
dependencies:
  - python=3.11
  - numpy
```

```bash
# Extract env name
grep "^name:" environment.yml | awk '{print $2}'
```

### Priority 3: `pyproject.toml`

Check if `{project_dir}/pyproject.toml` exists and look for conda-related configuration.

```toml
# pyproject.toml
[tool.conda]
env = "myenv"     # <-- use this if present
```

If no explicit conda config, note the `requires-python` version to help identify a matching environment.

### Priority 4: Auto-detect via helper script (Fallback)

When no configuration files are found, run the detection script:

```bash
python /path/to/skills/anaconda/scripts/detect_conda_env.py --project-dir /path/to/project
```

The script returns JSON with available environments and a suggestion. If there is exactly one non-`base` environment, use it automatically. Otherwise, **ask the user** to choose from the listed environments.

## Execution Format

Always use `conda run` to execute Python files. This does not require activating the environment and works safely in non-interactive shells:

```bash
# Basic execution
conda run -n {env_name} python script.py

# With arguments
conda run -n {env_name} python script.py arg1 arg2

# Run a module
conda run -n {env_name} python -m pytest

# Run with environment variables
conda run -n {env_name} --no-capture-output python script.py
```

> **Note**: Use `--no-capture-output` if the script produces real-time output (progress bars, live logs) that should be visible immediately.

## After Detection: Save for Future Use

Once you have confirmed the correct environment, offer to save it so Claude remembers next time:

**Option A**: Create `.claude/conda-env` (recommended):
```bash
mkdir -p .claude
echo "myenv" > .claude/conda-env
```

**Option B**: Add to `CLAUDE.md`:
```markdown
## Environment
Run Python files using conda environment: `myenv`
Example: `conda run -n myenv python script.py`
```

## Quick Reference

| Scenario | Command |
|---|---|
| Run a script | `conda run -n myenv python main.py` |
| List all envs | `conda env list` |
| Check env contents | `conda run -n myenv pip list` |
| Check Python version | `conda run -n myenv python --version` |
| Create env from file | `conda env create -f environment.yml` |
| Export env | `conda env export -n myenv > environment.yml` |

## Troubleshooting

**Environment not found**:
```bash
conda env list  # verify the environment name exists
```

**Import errors after correct env selected**:
```bash
conda run -n myenv pip list | grep package_name  # check if package is installed
conda run -n myenv pip install package_name       # install if missing
```

**`conda run` not available** (old conda version):
```bash
conda --version  # should be 4.6+
conda update conda
```

**Conda not in PATH**:
```bash
# Try common installation paths on Windows
"C:/Users/{username}/anaconda3/Scripts/conda" run -n myenv python script.py
"C:/Users/{username}/miniconda3/Scripts/conda" run -n myenv python script.py
```
