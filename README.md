# Anaconda-detect-env

A Claude Code skill that automatically detects and uses the correct conda virtual environment when executing Python files.

## Features

- **Multi-tool support**: Detects `micromamba` → `mamba` → `conda` in priority order, falling back to common installation paths when not on PATH
- **Multi-platform**: Full support for Windows (CMD / PowerShell / Git Bash / WSL), Linux, and macOS (including Apple Silicon)
- **Smart detection**: Reads environment config from 6 source files in priority order
- **Auto-fix suggestions**: When an environment is missing, provides the exact command to create it
- **Shell-aware**: Generates the correct activation command per shell type
- **Jupyter support**: Detects notebook kernelspec and provides execution commands

## Environment Detection Priority

| Priority | Source | How it's used |
|---|---|---|
| 1 | `.claude/conda-env` | Direct env name override |
| 2 | `environment.yml` | Parses `name:` field |
| 3 | `conda-lock.yml` | Parses `name:` field |
| 4 | `pyproject.toml` | Reads `[tool.conda] env` |
| 5 | `setup.cfg` | Reads `[tool:conda] env` |
| 6 | `.python-version` | Matches version to env name |
| 7 | Auto | Selects the only non-base env |

## Usage

### As a Claude Code Skill

Copy `SKILL.md` and `scripts/` to `~/.claude/skills/anaconda/`. Claude will automatically use this skill whenever you run Python files in a conda project.

### Detection Script (standalone)

```bash
python scripts/detect_conda_env.py --project-dir /path/to/project
```

Output example:

```json
{
  "detected_env": "myenv",
  "detection_source": "environment.yml",
  "env_exists": true,
  "conda_executable": "conda",
  "platform": "Windows",
  "shell": "powershell",
  "suggested_command": "conda run -n myenv --no-capture-output python script.py",
  "activate_command": "conda activate myenv  # then run: python script.py"
}
```

## Files

```
├── SKILL.md                    # Claude skill definition and instructions
└── scripts/
    └── detect_conda_env.py     # Standalone environment detection script
```

## Platform Support

| Platform | Shells | Notes |
|---|---|---|
| Windows | CMD, PowerShell, Git Bash, WSL | Auto-adds `--no-capture-output` |
| macOS | bash, zsh | Searches Homebrew paths (Apple Silicon) |
| Linux | bash, zsh, fish | Searches `/opt/conda`, `~/.local/bin` |

## License

Proprietary
