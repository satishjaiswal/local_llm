# 7B Model Quantizations & Alternatives Guide

## Current Setup Status
- ✅ **Q4_K_M**: Downloaded (4.07GB) - Working perfectly with llama.cpp
- 🔄 **Q5_K_M**: Downloading (expected ~5.13GB) - Higher quality
- ⏳ **Q8_0**: Available for download (7.70GB) - Maximum quality

## Quantization Comparison

| Quantization | File Size | RAM Usage | Quality Level | Best For |
|--------------|-----------|-----------|---------------|----------|
| **Q4_K_M** ✅ | 4.37 GB | ~6.9 GB | Good | Daily use, balanced performance |
| **Q5_K_M** 🔄 | 5.13 GB | ~7.6 GB | Better | Higher quality responses |
| **Q8_0** | 7.70 GB | ~10.2 GB | Best | Maximum quality, research use |

## Download Commands

### Mistral-7B-Instruct-v0.2 (Current Model)

```bash
# Q5_K_M (Higher Quality) - Currently downloading
curl -L --progress-bar -o ./models/mistral-7b-instruct-v0.2.Q5_K_M.gguf \
  "https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF/resolve/main/mistral-7b-instruct-v0.2.Q5_K_M.gguf"

# Q8_0 (Maximum Quality)
curl -L --progress-bar -o ./models/mistral-7b-instruct-v0.2.Q8_0.gguf \
  "https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF/resolve/main/mistral-7b-instruct-v0.2.Q8_0.gguf"
```

### Alternative 7B Models

#### 1. Llama-2-7B-Chat (Meta's Official)
```bash
# Q4_K_M
curl -L --progress-bar -o ./models/llama-2-7b-chat.Q4_K_M.gguf \
  "https://huggingface.co/TheBloke/Llama-2-7B-Chat-GGUF/resolve/main/llama-2-7b-chat.Q4_K_M.gguf"

# Q5_K_M
curl -L --progress-bar -o ./models/llama-2-7b-chat.Q5_K_M.gguf \
  "https://huggingface.co/TheBloke/Llama-2-7B-Chat-GGUF/resolve/main/llama-2-7b-chat.Q5_K_M.gguf"
```

#### 2. Zephyr-7B-β (Instruction-tuned Mistral)
```bash
# Q4_K_M
curl -L --progress-bar -o ./models/zephyr-7b-beta.Q4_K_M.gguf \
  "https://huggingface.co/TheBloke/zephyr-7B-beta-GGUF/resolve/main/zephyr-7b-beta.Q4_K_M.gguf"

# Q5_K_M
curl -L --progress-bar -o ./models/zephyr-7b-beta.Q5_K_M.gguf \
  "https://huggingface.co/TheBloke/zephyr-7B-beta-GGUF/resolve/main/zephyr-7b-beta.Q5_K_M.gguf"
```

#### 3. Code Llama 7B Instruct (Coding Specialist)
```bash
# Q4_K_M
curl -L --progress-bar -o ./models/codellama-7b-instruct.Q4_K_M.gguf \
  "https://huggingface.co/TheBloke/CodeLlama-7B-Instruct-GGUF/resolve/main/codellama-7b-instruct.Q4_K_M.gguf"

# Q5_K_M
curl -L --progress-bar -o ./models/codellama-7b-instruct.Q5_K_M.gguf \
  "https://huggingface.co/TheBloke/CodeLlama-7B-Instruct-GGUF/resolve/main/codellama-7b-instruct.Q5_K_M.gguf"
```

## Usage Examples

### Testing Different Quantizations
```bash
# Q4_K_M (Current)
python local_llm_cli.py ask "Explain quantum computing" \
  --backend llamacpp --model ./models/mistral-7b-instruct-v0.2.Q4_K_M.gguf

# Q5_K_M (Higher Quality)
python local_llm_cli.py ask "Explain quantum computing" \
  --backend llamacpp --model ./models/mistral-7b-instruct-v0.2.Q5_K_M.gguf

# Q8_0 (Maximum Quality)
python local_llm_cli.py ask "Explain quantum computing" \
  --backend llamacpp --model ./models/mistral-7b-instruct-v0.2.Q8_0.gguf
```

### Testing Alternative Models
```bash
# Llama-2-7B-Chat
python local_llm_cli.py chat \
  --backend llamacpp --model ./models/llama-2-7b-chat.Q4_K_M.gguf

# Zephyr-7B-β (Great for complex reasoning)
python local_llm_cli.py chat \
  --backend llamacpp --model ./models/zephyr-7b-beta.Q4_K_M.gguf

# Code Llama (Best for programming)
python local_llm_cli.py chat --preset coding \
  --backend llamacpp --model ./models/codellama-7b-instruct.Q4_K_M.gguf
```

## Model Characteristics

### Mistral-7B-Instruct-v0.2 ⭐ (Current)
- **Strengths**: Excellent general performance, good instruction following
- **Best for**: General chat, reasoning, balanced performance
- **Context**: 32K tokens

### Llama-2-7B-Chat
- **Strengths**: Meta's official model, well-tested, reliable
- **Best for**: Conservative choice, research reproducibility
- **Context**: 4K tokens

### Zephyr-7B-β
- **Strengths**: Strong reasoning, complex task handling
- **Best for**: Complex questions, multi-step reasoning
- **Context**: 32K tokens

### Code Llama 7B Instruct
- **Strengths**: Specialized for code generation and debugging
- **Best for**: Programming tasks, code explanation, debugging
- **Context**: 16K tokens

## Performance Expectations

### Your System (Apple Silicon, 24GB RAM)
- **Q4_K_M**: ~5s first token, ~7GB RAM
- **Q5_K_M**: ~6s first token, ~8GB RAM  
- **Q8_0**: ~8s first token, ~11GB RAM

### Quality Differences
- **Q4_K_M → Q5_K_M**: Noticeable improvement in coherence and detail
- **Q5_K_M → Q8_0**: Subtle but measurable improvement in nuanced responses

## Quick Test Script

Create a comparison test:
```bash
# Test all quantizations with the same prompt
for model in Q4_K_M Q5_K_M Q8_0; do
  echo "Testing $model..."
  python local_llm_cli.py ask "Write a haiku about programming" \
    --backend llamacpp \
    --model ./models/mistral-7b-instruct-v0.2.$model.gguf \
    --max-tokens 100
  echo "---"
done
```

## Storage Requirements

Total space needed for all variants:
- **Current setup**: ~4GB (Q4_K_M only)
- **With Q5_K_M**: ~9GB 
- **With Q8_0**: ~16GB
- **All Mistral variants**: ~17GB
- **All models + variants**: ~50GB+

Choose based on your available disk space and quality requirements!
