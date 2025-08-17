# Local LLM CLI

A lightweight, feature-rich command-line interface for chatting with local Large Language Models using multiple backends. Supports interactive chat sessions, one-shot queries, and persistent conversation history.

## Features

- **Multiple Backend Support**: Ollama, GPT4All, and llama.cpp
- **Interactive REPL**: Real-time streaming chat interface
- **One-shot Mode**: Quick queries without entering interactive mode
- **Persistent History**: JSON-based conversation storage
- **Rich Console Output**: Beautiful formatting with progress indicators
- **Automatic Setup**: One-command installation and model downloading
- **Cross-platform**: macOS and Linux support

## Quick Start

```bash
# Run the setup script (installs dependencies, downloads models, starts CLI)
./start.sh

# Or manually activate environment and run
source .venv/bin/activate
python local_llm_cli.py chat -m llama3.1
```

## Installation

### Automatic Setup (Recommended)

The `start.sh` script handles everything automatically:

```bash
./start.sh
```

This will:
1. Create a Python virtual environment
2. Install all dependencies from `requirements.txt`
3. Install Ollama (macOS via Homebrew)
4. Download the default model (llama3.1 for Ollama)
5. Launch the interactive CLI

### Manual Setup

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Install Ollama (macOS)
brew install ollama

# Pull a model
ollama pull llama3.1
```

## Usage Examples

### Interactive Chat (Default: Ollama)
```bash
python local_llm_cli.py chat -m llama3.1
```

### One-shot Query
```bash
python local_llm_cli.py ask "Explain quantum computing briefly" -m llama3.1
```

### GPT4All Backend
```bash
# Interactive chat
python local_llm_cli.py chat --backend gpt4all --model orca-mini-3b-gguf2-q4_0

# One-shot query
python local_llm_cli.py ask "What is machine learning?" --backend gpt4all --model orca-mini-3b-gguf2-q4_0
```

### llama.cpp Backend
```bash
# Interactive chat
python local_llm_cli.py chat --backend llamacpp --model ./models/orca-mini-3b-gguf2-q4_0.gguf --ctx 4096

# One-shot query
python local_llm_cli.py ask "Explain neural networks" --backend llamacpp --model ./models/orca-mini-3b-gguf2-q4_0.gguf
```

## Backend Details

### 1. Ollama Backend (Default)
- **Requirements**: Ollama server running locally
- **Installation**: Automatic via `start.sh` or `brew install ollama`
- **Models**: Uses Ollama's model registry (llama3.1, codellama, etc.)
- **Features**: HTTP API communication, streaming responses
- **Best for**: Easy setup, wide model selection, regular updates

### 2. GPT4All Backend
- **Requirements**: gpt4all Python package
- **Models**: Downloads .gguf models automatically (orca-mini-3b, etc.)
- **Features**: Local inference, no server required
- **Best for**: Offline usage, privacy-focused applications

### 3. llama.cpp Backend
- **Requirements**: llama-cpp-python package
- **Models**: Local .gguf model files
- **Features**: Metal acceleration (macOS), configurable context window
- **Best for**: Performance optimization, custom model configurations

## Command Line Options

### Global Options
- `--backend, -b`: Choose backend (ollama, gpt4all, llamacpp)
- `--model, -m`: Model name or path
- `--temperature, -t`: Sampling temperature (0.0-2.0)
- `--top-p`: Top-p sampling (0.0-1.0)
- `--max-tokens, -T`: Maximum tokens to generate
- `--ctx`: Context window size (llama.cpp, Ollama passthrough)
- `--system`: Custom system prompt
- `--history`: Custom history file path

### Interactive Commands
While in chat mode, use these commands:
- `:help` - Show available commands
- `:clear` - Clear conversation history (keeps system prompt)
- `:show` - Display last assistant response
- `:save` - Save conversation to disk
- `Ctrl+C` or `Ctrl+D` - Exit

## File Structure

```
local_llm/
├── local_llm_cli.py      # Main CLI application
├── start.sh              # Automatic setup script
├── requirements.txt      # Python dependencies
├── README.md            # This file
├── .venv/               # Virtual environment (created by start.sh)
├── models/              # Downloaded model files
│   └── orca-mini-3b-gguf2-q4_0.gguf
├── .chat_history.json   # Interactive session history
└── .chat_history_oneshot.json  # One-shot query history
```

## Dependencies

Core dependencies (automatically installed):
- `typer[all]` - CLI framework with rich features
- `rich` - Beautiful console output and formatting
- `requests` - HTTP client for Ollama backend
- `gpt4all` - GPT4All model inference
- `llama-cpp-python` - llama.cpp Python bindings

## Configuration

The CLI uses a `config.json` file for default settings, making it easy to customize behavior without command-line arguments.

### Configuration File (config.json)

The configuration file supports:
- **Default settings**: Backend, model, generation parameters
- **Backend-specific configs**: Host URLs, model directories, default models
- **Generation presets**: Pre-configured parameter sets for different use cases
- **UI preferences**: Console output settings

Example configuration structure:
```json
{
  "default": {
    "backend": "ollama",
    "model": "llama3.1",
    "temperature": 0.7,
    "top_p": 0.95,
    "max_tokens": 512,
    "system_prompt": "You are a concise, helpful assistant."
  },
  "backends": {
    "ollama": {
      "host": "http://localhost:11434",
      "default_model": "llama3.1"
    },
    "gpt4all": {
      "default_model": "orca-mini-3b-gguf2-q4_0",
      "model_directory": "./models"
    }
  },
  "generation": {
    "presets": {
      "creative": {"temperature": 1.2, "top_p": 0.9, "max_tokens": 1024},
      "focused": {"temperature": 0.3, "top_p": 0.7, "max_tokens": 256},
      "coding": {"temperature": 0.1, "top_p": 0.5, "max_tokens": 1024}
    }
  }
}
```

### Using Generation Presets

Apply presets via command line:
```bash
# Use creative preset for more varied responses
python local_llm_cli.py chat --preset creative

# Use focused preset for precise answers
python local_llm_cli.py ask "What is Python?" --preset focused

# Use coding preset for programming tasks
python local_llm_cli.py chat --preset coding --system "You are a coding assistant"
```

Or during interactive chat:
```
You: :preset creative
Applied preset 'creative': temp=1.2, top_p=0.9, max_tokens=1024
```

### Environment Variables
- `OLLAMA_HOST` - Custom Ollama server URL (default: http://localhost:11434)

### Model Storage
- **Ollama**: Models managed by Ollama service
- **GPT4All**: Models downloaded to `~/.cache/gpt4all/`
- **llama.cpp**: Models stored in `./models/` directory

## Advanced Usage

### Custom System Prompts
```bash
python local_llm_cli.py chat --system "You are a helpful coding assistant" -m llama3.1
```

### Custom History Files
```bash
python local_llm_cli.py chat --history ./project_chat.json -m llama3.1
```

### Performance Tuning
```bash
# High creativity
python local_llm_cli.py chat -t 1.2 --top-p 0.9 -m llama3.1

# Focused responses
python local_llm_cli.py chat -t 0.3 --top-p 0.7 -m llama3.1

# Large context window (llama.cpp)
python local_llm_cli.py chat --backend llamacpp --ctx 8192 --model ./models/model.gguf
```

## Troubleshooting

### Common Issues

1. **"ModuleNotFoundError: No module named 'typer'"**
   - Solution: Run `./start.sh` or activate virtual environment with `source .venv/bin/activate`

2. **Ollama connection refused**
   - Solution: Start Ollama service with `ollama serve` or restart with `brew services restart ollama`

3. **GPT4All model not found**
   - Solution: The script automatically downloads models, but ensure you have sufficient disk space

4. **llama.cpp slow performance**
   - Solution: Ensure Metal acceleration is working (macOS) or consider GPU acceleration options

### Performance Tips

- **macOS**: llama.cpp automatically uses Metal acceleration
- **Memory**: Larger models require more RAM (3B models ~4GB, 7B models ~8GB)
- **Context**: Larger context windows use more memory but provide better conversation continuity

## Development

### Adding New Backends
1. Create a new backend class inheriting from `Backend`
2. Implement the `stream()` method
3. Add backend selection logic in `pick_backend()`
4. Update CLI help text and documentation

### Extending Features
- The codebase uses a modular design with clear separation between backends
- Rich console library provides extensive formatting options
- Typer framework enables easy CLI extension

## License

This project is open source. Feel free to modify and distribute according to your needs.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test with all three backends
5. Submit a pull request

## Support

For issues and questions:
1. Check the troubleshooting section
2. Review backend-specific documentation
3. Test with different models and parameters
4. Check system requirements and dependencies
