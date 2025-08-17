# Local LLM CLI

A lightweight, feature-rich command-line interface for chatting with local Large Language Models (LLMs) using multiple backends. Run powerful AI models entirely on your machine with no internet connection required.

## 🚀 Features

- **Multiple Backends**: Support for Ollama, GPT4All, and llama.cpp
- **Interactive Chat**: Full-featured REPL with streaming responses
- **One-shot Queries**: Quick question-and-answer mode
- **Rich UI**: Beautiful terminal interface with syntax highlighting
- **Session Management**: Persistent chat history with JSON storage
- **Flexible Configuration**: Extensive customization via config files
- **Generation Presets**: Pre-configured settings for different use cases
- **Context Management**: Smart context window handling for long conversations
- **Model Selection Menu**: Interactive model and backend selection

## 📋 Requirements

- Python 3.8+
- 8GB+ RAM recommended (4GB minimum)
- macOS, Linux, or Windows

## 🛠️ Installation

### 1. Clone the Repository
```bash
git clone https://github.com/satishjaiswal/local_llm.git
cd local_llm
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Create Models Directory
```bash
mkdir -p models
```

### 4. Download a Model
Choose one of the following options:

#### Option A: Quick Start with Mistral-7B (Recommended)
```bash
# Download Q4_K_M quantization (4.4GB, good quality/speed balance)
curl -L --progress-bar -o ./models/mistral-7b-instruct-v0.2.Q4_K_M.gguf \
  "https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF/resolve/main/mistral-7b-instruct-v0.2.Q4_K_M.gguf"
```

#### Option B: Use Ollama (Requires Ollama Installation)
```bash
# Install Ollama first: https://ollama.ai
ollama pull llama3.1
```

#### Option C: Browse More Models
See [model_guide.md](model_guide.md) for detailed model recommendations and download commands.

## 🎯 Quick Start

### Interactive Chat
```bash
# Start interactive chat with model selection menu
python local_llm_cli.py chat

# Or specify model directly
python local_llm_cli.py chat --backend llamacpp --model ./models/mistral-7b-instruct-v0.2.Q4_K_M.gguf
```

### One-shot Questions
```bash
# Ask a single question
python local_llm_cli.py ask "Explain quantum computing in simple terms" --model ./models/mistral-7b-instruct-v0.2.Q4_K_M.gguf
```

## 📖 Usage Examples

### Basic Commands

```bash
# Interactive chat with Ollama (default)
python local_llm_cli.py chat -m llama3.1

# One-shot with GPT4All
python local_llm_cli.py ask "Write a Python function to sort a list" \
  --backend gpt4all --model ./models/mistral-7b-instruct-v0.2.Q4_K_M.gguf

# Chat with llama.cpp backend
python local_llm_cli.py chat \
  --backend llamacpp \
  --model ./models/mistral-7b-instruct-v0.2.Q4_K_M.gguf \
  --preset creative
```

### Advanced Options

```bash
# Custom generation parameters
python local_llm_cli.py chat \
  --model ./models/mistral-7b-instruct-v0.2.Q4_K_M.gguf \
  --temperature 0.8 \
  --top-p 0.9 \
  --max-tokens 1024 \
  --system "You are a helpful coding assistant."

# Use generation presets
python local_llm_cli.py chat --preset coding  # Low temperature for code
python local_llm_cli.py chat --preset creative  # High temperature for creativity
python local_llm_cli.py chat --preset focused  # Very low temperature for facts

# Custom history file
python local_llm_cli.py chat --history ./my_project_chat.json
```

### Interactive Chat Commands

Once in chat mode, you can use these commands:
- `:help` - Show available commands
- `:clear` - Clear chat history (keeps system prompt)
- `:show` - Show last assistant reply again
- `:save` - Save history to disk immediately
- `:preset <name>` - Apply generation preset (creative, balanced, focused, coding)

## ⚙️ Configuration

The `config.json` file allows extensive customization:

### Backend Configuration
```json
{
  "default": {
    "backend": "ollama",
    "model": "llama3.1",
    "temperature": 0.7,
    "system_prompt": "You are a helpful assistant."
  },
  "backends": {
    "ollama": {
      "host": "http://localhost:11434",
      "default_model": "llama3.1"
    },
    "gpt4all": {
      "default_model": "mistral-7b-instruct-v0.2.Q4_K_M.gguf",
      "model_directory": "./models"
    },
    "llamacpp": {
      "default_model": "./models/mistral-7b-instruct-v0.2.Q4_K_M.gguf",
      "default_ctx": 4096,
      "use_metal": true
    }
  }
}
```

### Generation Presets
```json
{
  "generation": {
    "presets": {
      "creative": {
        "temperature": 1.2,
        "top_p": 0.9,
        "max_tokens": 1024
      },
      "coding": {
        "temperature": 0.1,
        "top_p": 0.5,
        "max_tokens": 1024
      }
    }
  }
}
```

## 🔧 Backends

### Ollama
- **Best for**: Easy setup, model management
- **Requirements**: Ollama server running locally
- **Models**: Download via `ollama pull <model>`
- **Pros**: Automatic model management, good performance
- **Cons**: Requires separate Ollama installation

### GPT4All
- **Best for**: Cross-platform compatibility
- **Requirements**: GGUF model files
- **Models**: Download manually or via GPT4All
- **Pros**: No additional services needed
- **Cons**: Limited context window management

### llama.cpp (llamacpp)
- **Best for**: Maximum performance, Apple Silicon
- **Requirements**: GGUF model files
- **Models**: Download from Hugging Face
- **Pros**: Metal acceleration, best performance on Mac
- **Cons**: Manual model management

## 📊 Model Recommendations

| Model | Size | Best For | Backend |
|-------|------|----------|---------|
| **Mistral-7B-Instruct-v0.2** | 4-8GB | General chat, balanced performance | All |
| **Llama-3.1-8B** | 5-9GB | Latest capabilities, instruction following | Ollama |
| **Code Llama 7B** | 4-8GB | Programming, code generation | GPT4All, llamacpp |
| **Zephyr-7B-β** | 4-8GB | Complex reasoning, detailed responses | GPT4All, llamacpp |

See [model_guide.md](model_guide.md) for detailed model information and download commands.

## 🎨 Generation Presets

| Preset | Temperature | Use Case |
|--------|-------------|----------|
| **coding** | 0.1 | Code generation, precise answers |
| **focused** | 0.3 | Factual responses, research |
| **balanced** | 0.7 | General conversation |
| **creative** | 1.2 | Creative writing, brainstorming |

## 📁 File Structure

```
local_llm/
├── local_llm_cli.py      # Main CLI application
├── config.json           # Configuration file
├── requirements.txt      # Python dependencies
├── model_guide.md        # Model download guide
├── start.sh             # Quick start script (Linux/macOS)
├── start.ps1            # Quick start script (Windows PowerShell)
├── models/              # Model storage directory
├── .chat_history.json   # Default chat history
└── README.md           # This file
```

## 🚀 Quick Start Scripts

Use the provided start scripts for easy launching:

### Linux/macOS (Bash)
```bash
chmod +x start.sh
./start.sh
```

### Windows (PowerShell)
```powershell
# Run in PowerShell (may need to enable script execution)
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
.\start.ps1
```

### Script Features
Both startup scripts provide:
- **Automatic Environment Setup**: Creates Python virtual environment and installs dependencies
- **Backend Installation**: Automatically installs Ollama, GPT4All, or llama.cpp packages as needed
- **Model Management**: Downloads models automatically when URLs are provided
- **Interactive Mode**: Shows model selection menus when no backend/model specified
- **Flexible Configuration**: Supports all CLI parameters and options

### Script Examples

```bash
# Interactive mode (shows menus)
./start.sh                                    # Linux/macOS
.\start.ps1                                   # Windows

# Specific backend and model
./start.sh --backend ollama --model llama3.1  # Linux/macOS
.\start.ps1 -Backend ollama -Model llama3.1   # Windows

# One-shot question
./start.sh --backend ollama --model llama3.1 --mode ask --prompt "Explain quantum computing"  # Linux/macOS
.\start.ps1 -Backend ollama -Model llama3.1 -Mode ask -Prompt "Explain quantum computing"     # Windows

# Download and use llama.cpp model
./start.sh --backend llamacpp --model models/mistral-7b.gguf --llamacpp-url "https://example.com/model.gguf"  # Linux/macOS
.\start.ps1 -Backend llamacpp -Model "models\mistral-7b.gguf" -LlamacppUrl "https://example.com/model.gguf"  # Windows
```

## 🔍 Troubleshooting

### Common Issues

**"Model not found"**
- Ensure the model file exists in the specified path
- Check file permissions
- Verify the model format (should be .gguf for GPT4All/llamacpp)

**"Backend not available"**
- For Ollama: Ensure Ollama service is running (`ollama serve`)
- For GPT4All: Check if gpt4all package is installed
- For llamacpp: Verify llama-cpp-python installation

**"Out of memory"**
- Try a smaller quantization (Q4_K_M instead of Q8_0)
- Reduce context window with `--ctx` parameter
- Close other memory-intensive applications

**Slow performance**
- Use Q4_K_M quantization for better speed
- Enable Metal acceleration on macOS (llamacpp backend)
- Reduce max_tokens for faster responses

### Performance Tips

1. **For Apple Silicon Macs**: Use llamacpp backend with Metal acceleration
2. **For NVIDIA GPUs**: Use llamacpp with CUDA support
3. **For limited RAM**: Use Q4_K_M quantizations and smaller context windows
4. **For best quality**: Use Q8_0 quantizations with larger context windows

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- [Ollama](https://ollama.ai) for the excellent local LLM server
- [GPT4All](https://gpt4all.io) for the cross-platform LLM runtime
- [llama.cpp](https://github.com/ggerganov/llama.cpp) for the high-performance inference engine
- [Typer](https://typer.tiangolo.com) for the beautiful CLI framework
- [Rich](https://rich.readthedocs.io) for the rich terminal output

## 📞 Support

- 📖 Check [model_guide.md](model_guide.md) for model-specific help
- 🐛 Report issues on [GitHub Issues](https://github.com/satishjaiswal/local_llm/issues)
- 💬 Join discussions on [GitHub Discussions](https://github.com/satishjaiswal/local_llm/discussions)

---

**Happy chatting with your local LLMs! 🤖✨**
