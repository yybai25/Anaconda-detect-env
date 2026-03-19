---
name: anaconda
description: Helps Claude determine and use the correct Anaconda/conda virtual environment when executing Python files, with automatic detection from project configuration files.
license: Proprietary
---

# Anaconda / Conda Environment Skill

## Overview

This skill helps Claude automatically detect and use the correct conda virtual environment when executing Python files. It follows a priority-based detection algorithm, then runs Python via `conda run` for safe, non-interactive execution across Windows, Linux, and macOS.

## When to Use This Skill

Activate whenever:
- You need to run a Python file or Jupyter notebook (`.ipynb`)
- The user asks about conda/virtual environments or mentions Anaconda, Miniconda, Mamba, Micromamba
- A Python script fails with import errors suggesting the wrong environment
- You are asked to install packages or check Python version

---

## Step 1 — Detect the conda tool

Run the detection script first. It handles all platforms and shells automatically:

```bash
python ~/.claude/skills/anaconda/scripts/detect_conda_env.py --project-dir /path/to/project
```

The JSON output includes `conda_executable`, `platform`, `shell`, `suggested_command`, and `suggested_fix`.

### Tool preference: micromamba > mamba > conda

The script checks PATH first, then falls back to common installation paths per platform:

| Platform | Common paths searched |
|---|---|
| **Windows** | `%USERPROFILE%\anaconda3\Scripts\`, `%USERPROFILE%\miniconda3\Scripts\`, `%ProgramData%\miniforge3\Scripts\`, `%LOCALAPPDATA%\micromamba\` |
| **macOS** | `~/anaconda3/bin/`, `~/miniconda3/bin/`, `/opt/homebrew/*/bin/` (Apple Silicon), `/opt/miniconda3/bin/` |
| **Linux** | `~/anaconda3/bin/`, `~/miniconda3/bin/`, `/opt/conda/bin/`, `~/.local/bin/` (micromamba) |

If the tool is found off-PATH, the script returns its full path — use that exact path in commands.

---

## Step 2 — Detect the environment

Detection priority (stop at first match):

| Priority | Source | Key field |
|---|---|---|
| 1 | `.claude/conda-env` | raw env name |
| 2 | `environment.yml` | `name:` |
| 3 | `conda-lock.yml` | `name:` |
| 4 | `pyproject.toml` | `[tool.conda] env = "..."` |
| 5 | `setup.cfg` | `[tool:conda] env = ...` |
| 6 | `.python-version` | version → name match |
| 7 | auto | only non-base env |

---

## Step 3 — Execute Python

### Windows

```cmd
REM CMD — always use --no-capture-output for real-time output
conda run -n myenv --no-capture-output python script.py

REM PowerShell — same flag required
conda run -n myenv --no-capture-output python script.py

REM Git Bash — works without the flag, but adding it is safe
conda run -n myenv --no-capture-output python script.py
```

> **Why `--no-capture-output` on Windows?** Without it, `conda run` buffers all stdout/stderr until the process exits, making long-running scripts appear frozen.

### Linux / macOS

```bash
# Standard execution
conda run -n myenv python script.py

# With script arguments
conda run -n myenv python script.py arg1 arg2

# Run a module
conda run -n myenv python -m pytest

# Real-time output (optional on Unix, but harmless)
conda run -n myenv --no-capture-output python script.py
```

### WSL (Windows Subsystem for Linux)

WSL runs a Linux environment but lives on a Windows machine. Use the **Linux** conda installation inside WSL, not the Windows one:

```bash
# Inside WSL terminal — use the Linux conda path
~/anaconda3/bin/conda run -n myenv python script.py

# If conda is on PATH inside WSL:
conda run -n myenv python script.py
```

> Do **not** call `C:\Users\...\conda.exe` from inside WSL — use the Linux binary.

### Shell-activation fallback (conda < 4.6 only)

If `conda run` is unavailable, use shell-specific activation:

| Shell | Command |
|---|---|
| CMD | `conda activate myenv && python script.py` |
| PowerShell | `conda activate myenv` then `python script.py` |
| Git Bash | `source activate myenv && python script.py` |
| bash / zsh | `source activate myenv && python script.py` |
| fish | `conda activate myenv; and python script.py` |

---

## Jupyter Notebook Execution

1. Check the notebook's kernelspec to infer the environment:
   ```json
   "metadata": { "kernelspec": { "display_name": "Python (myenv)" } }
   ```

2. Execute (all platforms):
   ```bash
   conda run -n myenv jupyter nbconvert --to notebook --execute notebook.ipynb --output out.ipynb
   ```
   On Windows add `--no-capture-output` before `jupyter`.

3. Or suggest the user open it in VS Code / JupyterLab with the correct kernel.

---

## Environment Missing: Auto-Fix

When `env_exists: false`, use the `suggested_fix` from the script output. Quick reference:

| Situation | Fix |
|---|---|
| `environment.yml` exists | `{conda_exe} env create -f environment.yml` |
| No config file | `{conda_exe} create -n {env_name} python=3.11` |
| No env detected | `{conda_exe} env list` → ask user to choose |

---

## Package Dependency Check (on ImportError)

```bash
# 1. Check if installed
{conda_exe} run -n myenv pip show {package}

# 2. Install — try conda first, pip as fallback
{conda_exe} install -n myenv {package}
{conda_exe} run -n myenv pip install {package}
```

---

## After Detection: Save for Future Use

```bash
# Create .claude/conda-env  (Linux/macOS/Git Bash)
mkdir -p .claude && echo "myenv" > .claude/conda-env

# Windows CMD
mkdir .claude 2>nul & echo myenv > .claude\conda-env

# Windows PowerShell
New-Item -ItemType Directory -Force .claude | Out-Null
"myenv" | Set-Content .claude\conda-env
```

---

## Quick Reference

| Scenario | Command |
|---|---|
| Run a script (Linux/macOS) | `{conda_exe} run -n myenv python main.py` |
| Run a script (Windows) | `{conda_exe} run -n myenv --no-capture-output python main.py` |
| Run a notebook | `{conda_exe} run -n myenv jupyter nbconvert --to notebook --execute nb.ipynb` |
| List all envs | `{conda_exe} env list` |
| Check env contents | `{conda_exe} run -n myenv pip list` |
| Create env from file | `{conda_exe} env create -f environment.yml` |
| Create env manually | `{conda_exe} create -n myenv python=3.11` |
| Install package | `{conda_exe} install -n myenv numpy` |
| Export env | `{conda_exe} env export -n myenv > environment.yml` |

---

## Troubleshooting

### conda / mamba not found

**Windows** — try full paths:
```cmd
%USERPROFILE%\anaconda3\Scripts\conda run -n myenv python script.py
%USERPROFILE%\miniconda3\Scripts\conda run -n myenv python script.py
%ProgramData%\miniforge3\Scripts\mamba run -n myenv python script.py
```

**macOS (Apple Silicon)** — Homebrew installs under `/opt/homebrew`:
```bash
/opt/homebrew/anaconda3/bin/conda run -n myenv python script.py
/opt/homebrew/miniforge3/bin/mamba run -n myenv python script.py
```

**Linux**:
```bash
~/anaconda3/bin/conda run -n myenv python script.py
/opt/conda/bin/conda run -n myenv python script.py
```

### Environment not found

```bash
{conda_exe} env list
# If environment.yml exists:
{conda_exe} env create -f environment.yml
```

### Output appears frozen / no output on Windows

```cmd
conda run -n myenv --no-capture-output python script.py
```

### `conda run` command not found (conda < 4.6)

```bash
conda --version   # must be 4.6+
conda update conda
# Or install mamba which always has 'run':
conda install -n base -c conda-forge mamba
```

### Import errors after correct env selected

```bash
{conda_exe} run -n myenv pip show {package}
{conda_exe} install -n myenv {package}
{conda_exe} run -n myenv pip install {package}
```

### PowerShell execution policy blocks conda

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
# Re-initialise conda for PowerShell:
conda init powershell
```
