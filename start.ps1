#!/usr/bin/env pwsh
#Requires -Version 5.1

<#
.SYNOPSIS
    Local LLM CLI startup script for Windows PowerShell

.DESCRIPTION
    This script sets up the environment and launches the Local LLM CLI with various backends.
    Supports Ollama, GPT4All, and llama.cpp backends with automatic dependency installation.

.PARAMETER Backend
    Backend to use: ollama, gpt4all, or llamacpp

.PARAMETER Model
    Model name or path (depends on backend)

.PARAMETER Mode
    Mode to run: chat or ask

.PARAMETER Prompt
    Prompt text (required when Mode is 'ask')

.PARAMETER Ctx
    Context window size

.PARAMETER VenvDir
    Virtual environment directory

.PARAMETER Gpt4allUrl
    URL to download GPT4All model

.PARAMETER LlamacppUrl
    URL to download llama.cpp model

.PARAMETER HistoryFile
    Chat history file path

.PARAMETER Interactive
    Enable interactive menus when backend/model not specified

.PARAMETER NoInteractive
    Disable interactive menus

.EXAMPLE
    .\start.ps1
    # Interactive mode with model selection menus

.EXAMPLE
    .\start.ps1 -Backend ollama -Model llama3.1 -Mode chat
    # Traditional mode with explicit parameters

.EXAMPLE
    .\start.ps1 -Backend ollama -Model llama3.1 -Mode ask -Prompt "Explain CAP theorem"
    # One-shot question mode

.EXAMPLE
    .\start.ps1 -Backend llamacpp -Model "models\mistral-7b-instruct.gguf" -LlamacppUrl "https://example.com/model.gguf"
    # llama.cpp with model download
#>

param(
    [ValidateSet("ollama", "gpt4all", "llamacpp", "")]
    [string]$Backend = "",
    
    [string]$Model = "",
    
    [ValidateSet("chat", "ask")]
    [string]$Mode = "chat",
    
    [string]$Prompt = "",
    
    [string]$Ctx = "4096",
    
    [string]$VenvDir = ".venv",
    
    [string]$Gpt4allUrl = "",
    
    [string]$LlamacppUrl = "",
    
    [string]$HistoryFile = ".chat_history.json",
    
    [switch]$Interactive,
    
    [switch]$NoInteractive,
    
    [switch]$Help
)

# -----------------------------
# Configuration
# -----------------------------
$ErrorActionPreference = "Stop"

# Default models and URLs for each backend
$DefaultOllamaModel = "llama3.1"
$DefaultGpt4allModel = "orca-mini-3b-gguf2-q4_0.gguf"
$DefaultGpt4allUrl = ""  # GPT4All will auto-download from their registry
$DefaultLlamacppModel = "models\llama-2-7b-chat.Q4_K_M.gguf"
$DefaultLlamacppUrl = "https://huggingface.co/TheBloke/Llama-2-7B-Chat-GGUF/resolve/main/llama-2-7b-chat.Q4_K_M.gguf"

# Determine if interactive mode should be enabled
$IsInteractive = $true
if ($NoInteractive) {
    $IsInteractive = $false
} elseif ($Interactive) {
    $IsInteractive = $true
} elseif ($Backend -and $Model) {
    $IsInteractive = $false
}

# -----------------------------
# Helper Functions
# -----------------------------
function Write-Log {
    param([string]$Message)
    Write-Host "[setup] $Message" -ForegroundColor Cyan
}

function Write-Error-Exit {
    param([string]$Message)
    Write-Host "[error] $Message" -ForegroundColor Red
    exit 1
}

function Show-Usage {
    Get-Help $PSCommandPath -Detailed
    exit 0
}

function Test-CommandExists {
    param([string]$Command)
    $null = Get-Command $Command -ErrorAction SilentlyContinue
    return $?
}

function Install-Ollama {
    Write-Log "Installing Ollama for Windows..."
    
    # Check if winget is available (Windows 10 1709+ / Windows 11)
    if (Test-CommandExists "winget") {
        Write-Log "Installing Ollama via winget..."
        try {
            winget install --id=Ollama.Ollama -e --silent
        } catch {
            Write-Log "winget installation failed, trying manual download..."
            Install-OllamaManual
        }
    } else {
        Install-OllamaManual
    }
}

function Install-OllamaManual {
    Write-Log "Downloading Ollama installer..."
    $installerPath = "$env:TEMP\OllamaSetup.exe"
    
    try {
        Invoke-WebRequest -Uri "https://ollama.com/download/windows" -OutFile $installerPath -UseBasicParsing
        Write-Log "Running Ollama installer..."
        Start-Process -FilePath $installerPath -ArgumentList "/S" -Wait
        
        # Add Ollama to PATH if not already there
        $ollamaPath = "$env:LOCALAPPDATA\Programs\Ollama"
        if (Test-Path $ollamaPath) {
            $currentPath = [Environment]::GetEnvironmentVariable("PATH", "User")
            if ($currentPath -notlike "*$ollamaPath*") {
                [Environment]::SetEnvironmentVariable("PATH", "$currentPath;$ollamaPath", "User")
                $env:PATH += ";$ollamaPath"
            }
        }
        
        Remove-Item $installerPath -ErrorAction SilentlyContinue
    } catch {
        Write-Error-Exit "Failed to download or install Ollama. Please install manually from https://ollama.com/download"
    }
}

function Ensure-Ollama {
    if (-not (Test-CommandExists "ollama")) {
        Write-Log "Ollama CLI not found. Installing automatically..."
        Install-Ollama
        
        # Verify installation
        if (-not (Test-CommandExists "ollama")) {
            Write-Error-Exit "Ollama installation failed. Please install manually from https://ollama.com/download"
        }
        Write-Log "Ollama installed successfully!"
    }
    
    # Check if Ollama server is running
    $checkUrl = "http://localhost:11434/api/tags"
    try {
        $null = Invoke-WebRequest -Uri $checkUrl -UseBasicParsing -TimeoutSec 5
    } catch {
        Write-Log "Starting Ollama service..."
        Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
        
        # Wait for server to start
        $maxAttempts = 30
        for ($i = 1; $i -le $maxAttempts; $i++) {
            try {
                $null = Invoke-WebRequest -Uri $checkUrl -UseBasicParsing -TimeoutSec 2
                break
            } catch {
                if ($i -eq $maxAttempts) {
                    Write-Error-Exit "Ollama server did not become ready on :11434"
                }
                Start-Sleep -Seconds 1
            }
        }
    }
}

function Download-IfMissing {
    param(
        [string]$Destination,
        [string]$Url
    )
    
    if (Test-Path $Destination) {
        Write-Log "Model already exists: $Destination"
    } else {
        $destDir = Split-Path $Destination -Parent
        if ($destDir -and -not (Test-Path $destDir)) {
            New-Item -ItemType Directory -Path $destDir -Force | Out-Null
        }
        
        Write-Log "Downloading model → $Destination"
        try {
            # Use BITS transfer for better progress and resume capability
            if (Get-Module -ListAvailable -Name BitsTransfer) {
                Import-Module BitsTransfer
                Start-BitsTransfer -Source $Url -Destination $Destination -DisplayName "Downloading model..."
            } else {
                Invoke-WebRequest -Uri $Url -OutFile $Destination -UseBasicParsing
            }
        } catch {
            Write-Error-Exit "Download failed: $Url"
        }
    }
}

# -----------------------------
# Main Script
# -----------------------------

if ($Help) {
    Show-Usage
}

# Set default models based on backend
if (-not $Model) {
    switch ($Backend) {
        "ollama" {
            $Model = $DefaultOllamaModel
        }
        "gpt4all" {
            $Model = $DefaultGpt4allModel
            if (-not $Gpt4allUrl) {
                $Gpt4allUrl = $DefaultGpt4allUrl
            }
        }
        "llamacpp" {
            $Model = $DefaultLlamacppModel
            if (-not $LlamacppUrl) {
                $LlamacppUrl = $DefaultLlamacppUrl
            }
        }
    }
}

# Pre-flight checks
if (-not (Test-Path "local_llm_cli.py")) {
    Write-Error-Exit "local_llm_cli.py not found in current directory."
}

if (-not (Test-CommandExists "python")) {
    Write-Error-Exit "python not found. Install Python 3.8+ from https://python.org"
}

# -----------------------------
# Python venv & dependencies
# -----------------------------
Write-Log "Creating virtual environment at $VenvDir (if missing)..."

if (-not (Test-Path $VenvDir)) {
    python -m venv $VenvDir
}

# Activate virtual environment
$activateScript = Join-Path $VenvDir "Scripts\Activate.ps1"
if (Test-Path $activateScript) {
    & $activateScript
} else {
    Write-Error-Exit "Failed to create or activate virtual environment"
}

$venvPython = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    $venvPython = "python"  # Fallback to system python
}

Write-Log "Upgrading pip, setuptools, wheel..."
& $venvPython -m pip install --upgrade pip setuptools wheel

Write-Log "Installing packages from requirements.txt..."
if (Test-Path "requirements.txt") {
    & $venvPython -m pip install -r requirements.txt
} else {
    Write-Log "No requirements.txt found, installing core packages..."
    & $venvPython -m pip install 'typer[all]' rich requests
    
    # In interactive mode, install all backend packages to support any selection
    if ($IsInteractive -and -not $Backend) {
        Write-Log "Interactive mode: installing all backend packages..."
        & $venvPython -m pip install gpt4all llama-cpp-python
    } else {
        switch ($Backend) {
            "ollama" {
                Write-Log "Backend: ollama → no extra Python deps needed."
            }
            "gpt4all" {
                Write-Log "Backend: gpt4all → installing package..."
                & $venvPython -m pip install gpt4all
            }
            "llamacpp" {
                Write-Log "Backend: llama.cpp → installing package..."
                & $venvPython -m pip install llama-cpp-python
            }
            default {
                if ($Backend) {
                    Write-Error-Exit "Unsupported backend: $Backend"
                }
            }
        }
    }
}

# -----------------------------
# Backend-specific setup
# -----------------------------

# Skip backend-specific setup in interactive mode when backend is not specified
if ($IsInteractive -and -not $Backend) {
    Write-Log "Interactive mode: skipping backend-specific setup (will be handled by CLI)..."
} else {
    switch ($Backend) {
        "ollama" {
            Ensure-Ollama
            Write-Log "Pulling Ollama model: $Model"
            ollama pull $Model
        }
        "gpt4all" {
            # GPT4All handles model downloading automatically from their registry
            Write-Log "GPT4All will auto-download model: $Model"
        }
        "llamacpp" {
            if (-not (Test-Path $Model)) {
                if (-not $LlamacppUrl) {
                    Write-Error-Exit "MODEL '$Model' not found. Provide -LlamacppUrl to download."
                }
                Download-IfMissing $Model $LlamacppUrl
            }
        }
        default {
            if ($Backend) {
                Write-Error-Exit "Unsupported backend: $Backend"
            }
        }
    }
}

# -----------------------------
# Run the application
# -----------------------------
if ($IsInteractive -and -not $Backend) {
    Write-Log "Launching local_llm_cli.py in interactive mode..."
} else {
    Write-Log "Launching local_llm_cli.py ($Backend)..."
}

# Build command arguments
$cliArgs = @(
    "--ctx", $Ctx
    "--history", $HistoryFile
)

# Add interactive flag
if ($IsInteractive) {
    $cliArgs += "--interactive"
} else {
    $cliArgs += "--no-interactive"
}

# Add backend and model if specified
if ($Backend) {
    $cliArgs += "--backend", $Backend
}
if ($Model) {
    $cliArgs += "--model", $Model
}

# Execute the appropriate command
if ($Mode -eq "ask") {
    if (-not $Prompt) {
        Write-Error-Exit "--mode ask requires --prompt"
    }
    & $venvPython local_llm_cli.py ask $Prompt @cliArgs
} else {
    & $venvPython local_llm_cli.py chat @cliArgs
}
