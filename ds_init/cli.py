from __future__ import annotations  # This allows forward-referencing types (helps with typing in Python 3.10+)

import argparse  # This provides standard-library command line parsing (no extra dependency)
import os  # This gives access to environment variables and OS-level behaviors
import subprocess  # This allows us to run shell commands (like git init) safely
import sys  # This gives us access to system-level info like exit codes and argv
from dataclasses import dataclass  # This allows a clean config object to carry CLI options
from pathlib import Path  # This gives safe cross-platform file path operations (Windows/macOS/Linux)
from typing import Optional  # This provides Optional[T] typing for values that may be None


@dataclass  # This decorator makes a small “data container” class without boilerplate
class ProjectOptions:  # This class holds all settings that control project generation
    project_name: str  # The folder name for the generated project
    destination_dir: Path  # The parent directory where the project folder will be created
    init_git: bool  # Whether we should run git init in the new project folder
    include_docker: bool  # Whether we should generate Dockerfile + docker-compose.yml
    include_notebook: bool  # Whether we should generate a starter notebook file
    python_version: str  # Which Python version to pin in generated config files
    kaggle_dataset: Optional[str]  # Optional Kaggle dataset identifier like "zynicide/wine-reviews"


def _safe_print(message: str) -> None:  # This helper prints messages in a consistent way
    print(message)  # We use print() because this tool is interactive and user-facing


def _run_command(command: list[str], cwd: Path) -> int:  # This runs a shell command in a specific folder
    try:  # We wrap subprocess in try/except so we can fail gracefully
        result = subprocess.run(  # subprocess.run executes the command and waits for it to finish
            command,  # This is the command list, e.g. ["git", "init"]
            cwd=str(cwd),  # This sets the directory where the command runs
            check=False,  # We do not raise exceptions automatically; we handle non-zero ourselves
            capture_output=True,  # This captures stdout/stderr so we can show useful error messages
            text=True,  # This returns stdout/stderr as strings instead of bytes
        )  # End subprocess.run call
        if result.returncode != 0:  # If the command failed, returncode will be non-zero
            _safe_print(f"Command failed: {' '.join(command)}")  # Show what command failed
            _safe_print(result.stderr.strip())  # Print stderr so the user sees the reason
        return result.returncode  # Return the exit code to caller for logic decisions
    except FileNotFoundError:  # This occurs if the executable (e.g. git) is not installed / not in PATH
        _safe_print(f"Missing executable: {command[0]} (is it installed and on PATH?)")  # Helpful guidance
        return 127  # 127 is a common “command not found” code


def _write_text_file(path: Path, content: str) -> None:  # This writes text to a file safely
    path.parent.mkdir(parents=True, exist_ok=True)  # Ensure the parent folder exists before writing
    path.write_text(content, encoding="utf-8")  # Write content as UTF-8 so it works everywhere


def _project_readme(project_name: str) -> str:  # This builds a README template for the generated project
    return (  # We return a single markdown string
        f"# {project_name}\n\n"  # Project title
        "## Overview\n"  # Section header
        "- What problem does this project solve?\n"  # Prompt for you to fill in later
        "- What data does it use?\n"  # Prompt for data description
        "- What is the output?\n\n"  # Prompt for deliverable description
        "## Tech Used\n"  # Section header for stack listing
        "- Python\n"  # Baseline language
        "- (Add libraries/services here)\n\n"  # Prompt for tech additions
        "## How to Run\n"  # Section header for run instructions
        "1. Create a virtual environment\n"  # Step guidance
        "2. Install requirements\n"  # Step guidance
        "3. Run the code / app\n\n"  # Step guidance
        "## What I Learned\n"  # Section that you will fill daily (this is critical for the challenge)
        "- \n"  # Placeholder bullet
    )  # End README string


def _requirements_txt() -> str:  # This builds a default requirements file for Python projects
    return (  # Return a string file
        "# Add your Python dependencies here\n"  # Instruction line
        "pandas\n"  # Common DS dependency
        "numpy\n"  # Common DS dependency
        "matplotlib\n"  # Common plotting dependency
    )  # End requirements content


def _dockerfile(python_version: str) -> str:  # This creates a simple Dockerfile template
    return (  # Return a multi-line Dockerfile string
        f"FROM python:{python_version}-slim\n"  # Base image pinned to requested Python version
        "WORKDIR /app\n"  # Set working directory inside container
        "COPY requirements.txt .\n"  # Copy requirements file into container
        "RUN pip install --no-cache-dir -r requirements.txt\n"  # Install dependencies without cache
        "COPY . .\n"  # Copy the rest of the project into container
        'CMD ["python", "-c", "print(\\"Container is ready\\")"]\n'  # Default command so container runs successfully
    )  # End Dockerfile content


def _docker_compose() -> str:  # This creates a simple docker-compose.yml template
    return (  # Return YAML as a string
        "services:\n"  # docker-compose services section
        "  app:\n"  # A single service called app
        "    build: .\n"  # Build the Dockerfile in the current directory
        "    volumes:\n"  # Bind mount so edits on host reflect in container
        "      - .:/app\n"  # Mount current folder to /app in container
        "    command: python -c \"print('Compose container is ready')\"\n"  # Default command for a smoke test
    )  # End compose content


def _starter_notebook_placeholder() -> str:  # This provides a placeholder notebook “file” as text
    return (  # We use .py here instead of a real .ipynb to keep Day 1 simple
        "# Starter notebook placeholder\n"  # Header comment
        "# Tip: rename to a .ipynb later or create notebooks/01_explore.ipynb in Jupyter\n"  # Guidance line
        "import pandas as pd  # pandas for loading and analyzing tabular data\n"  # Example import
        "print('Notebook starter loaded')  # sanity check so you know it runs\n"  # Example output
    )  # End placeholder content


def _create_structure(project_root: Path) -> None:  # This creates the standard folder structure
    (project_root / "data").mkdir(parents=True, exist_ok=True)  # Folder for raw/processed data files
    (project_root / "notebooks").mkdir(parents=True, exist_ok=True)  # Folder for Jupyter notebooks
    (project_root / "src").mkdir(parents=True, exist_ok=True)  # Folder for Python source code
    (project_root / "tests").mkdir(parents=True, exist_ok=True)  # Folder for unit tests
    (project_root / "reports").mkdir(parents=True, exist_ok=True)  # Folder for generated outputs/reports


def _maybe_init_git(project_root: Path, init_git: bool) -> None:  # This optionally initializes git
    if not init_git:  # If user did not request git initialization
        return  # Exit early and do nothing
    exit_code = _run_command(["git", "init"], cwd=project_root)  # Run "git init" in the project folder
    if exit_code == 0:  # If git init succeeded
        _safe_print("Initialized git repository.")  # Inform the user of success


def _maybe_pull_kaggle_dataset(project_root: Path, dataset: Optional[str]) -> None:  # Optional Kaggle dataset fetch
    if dataset is None:  # If user did not provide a Kaggle dataset argument
        return  # Exit early
    _safe_print(f"Attempting Kaggle download: {dataset}")  # Show the dataset identifier being used
    data_dir = project_root / "data"  # Set where downloaded data should go
    data_dir.mkdir(parents=True, exist_ok=True)  # Ensure the data folder exists
    exit_code = _run_command(  # Run kaggle CLI download command
        ["kaggle", "datasets", "download", "-d", dataset, "-p", str(data_dir)],  # Kaggle command with destination
        cwd=project_root,  # Run inside project folder
    )  # End run command
    if exit_code == 0:  # If kaggle download succeeded
        _safe_print("Kaggle dataset downloaded (zip). You may need to unzip it in /data.")  # Helpful next step
    else:  # If kaggle command failed
        _safe_print("Kaggle download failed. Ensure Kaggle CLI is installed and credentials are set up.")  # Guidance


def generate_project(options: ProjectOptions) -> Path:  # This is the main “generator” function
    project_root = options.destination_dir / options.project_name  # Compute the full path for the new project folder
    if project_root.exists():  # If the folder already exists, we should not overwrite silently
        raise FileExistsError(f"Target folder already exists: {project_root}")  # Stop with a clear message

    project_root.mkdir(parents=True, exist_ok=False)  # Create the project root folder (fail if it exists)
    _safe_print(f"Created project: {project_root}")  # Inform the user where the project was created

    _create_structure(project_root)  # Create standard subfolders
    _safe_print("Created folder structure.")  # Confirm structure creation

    _write_text_file(project_root / "README.md", _project_readme(options.project_name))  # Write README template
    _write_text_file(project_root / "requirements.txt", _requirements_txt())  # Write baseline requirements

    _write_text_file(project_root / ".gitignore", ".venv/\n__pycache__/\n.env\n")  # Basic ignore list for projects

    if options.include_notebook:  # If the user requested a starter notebook placeholder
        _write_text_file(project_root / "notebooks" / "00_starter.py", _starter_notebook_placeholder())  # Create it

    if options.include_docker:  # If the user requested Docker scaffolding
        _write_text_file(project_root / "Dockerfile", _dockerfile(options.python_version))  # Write Dockerfile
        _write_text_file(project_root / "docker-compose.yml", _docker_compose())  # Write docker-compose

    _maybe_init_git(project_root, options.init_git)  # Optionally run git init
    _maybe_pull_kaggle_dataset(project_root, options.kaggle_dataset)  # Optionally download Kaggle dataset

    return project_root  # Return the path so caller can print/use it


def build_parser() -> argparse.ArgumentParser:  # This defines the CLI arguments and help text
    parser = argparse.ArgumentParser(  # Create the argument parser object
        prog="ds-init",  # Name shown in usage/help messages
        description="Generate a clean data science project scaffold.",  # What the tool does
    )  # End parser creation

    parser.add_argument(  # Add required positional argument for the project name
        "project_name",  # This becomes options.project_name
        type=str,  # Project name is a string
        help="Name of the project folder to create (e.g., 'day01_ds_init').",  # Help message for user
    )  # End positional argument

    parser.add_argument(  # Add optional argument for destination folder
        "--dest",  # Command line flag
        type=str,  # This comes in as a string and we convert to Path later
        default=".",  # Default is current directory
        help="Destination directory to create the project in (default: current directory).",  # Help message
    )  # End dest argument

    parser.add_argument(  # Add flag for git initialization
        "--git",  # Command line flag
        action="store_true",  # If present, value becomes True
        help="Initialize a git repository inside the new project.",  # Help message
    )  # End git flag

    parser.add_argument(  # Add flag for Docker scaffolding
        "--docker",  # Command line flag
        action="store_true",  # If present, value becomes True
        help="Include Dockerfile and docker-compose.yml.",  # Help message
    )  # End docker flag

    parser.add_argument(  # Add flag for starter notebook placeholder
        "--notebook",  # Command line flag
        action="store_true",  # If present, value becomes True
        help="Include a starter notebooks/00_starter.py file.",  # Help message
    )  # End notebook flag

    parser.add_argument(  # Add argument for Python version pinning
        "--python-version",  # Command line flag
        type=str,  # Version string like 3.11
        default="3.11",  # Default version if user does not specify
        help="Python version for Docker base image (default: 3.11).",  # Help message
    )  # End python version argument

    parser.add_argument(  # Add optional Kaggle dataset download argument
        "--kaggle",  # Command line flag
        type=str,  # Dataset identifier string
        default=None,  # If not provided, we do nothing
        help="Optional Kaggle dataset identifier to download (requires Kaggle CLI).",  # Help message
    )  # End kaggle arg

    return parser  # Return parser so main() can parse arguments


def main() -> None:  # This is the entrypoint function called by the ds-init command
    parser = build_parser()  # Build the CLI parser
    args = parser.parse_args()  # Parse command line into args namespace

    options = ProjectOptions(  # Convert CLI args into our structured options object
        project_name=args.project_name,  # Use positional project name
        destination_dir=Path(args.dest).resolve(),  # Convert dest string into absolute Path
        init_git=bool(args.git),  # Convert git flag into boolean
        include_docker=bool(args.docker),  # Convert docker flag into boolean
        include_notebook=bool(args.notebook),  # Convert notebook flag into boolean
        python_version=str(args.python_version),  # Store python version string
        kaggle_dataset=args.kaggle,  # Store optional kaggle dataset string
    )  # End options creation

    try:  # Wrap generation so we can show clean errors instead of stack traces
        project_root = generate_project(options)  # Generate the project scaffold
        _safe_print(f"Done. Project created at: {project_root}")  # Success message with path
    except FileExistsError as e:  # Handle case where target folder already exists
        _safe_print(str(e))  # Print readable message
        sys.exit(2)  # Exit with non-zero so shells/scripts know it failed
    except Exception as e:  # Catch-all for unexpected errors
        _safe_print(f"Unexpected error: {e}")  # Print error message
        sys.exit(1)  # Exit with generic failure code


if __name__ == "__main__":  # This allows running `python -m ds_init.cli` for debugging
    main()  # Call the CLI entrypoint