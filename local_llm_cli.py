#!/usr/bin/env python3
"""
local_llm_cli.py

A lightweight CLI to chat with a *local* LLM using one of three backends:

- Ollama (default): talks to a local Ollama server via HTTP.
- GPT4All: runs a local .gguf model via the gpt4all Python package.
- llama.cpp (llama-cpp-python): runs a local .gguf model via llama_cpp.

Features:
- Interactive REPL with streaming tokens.
- One-shot prompt mode.
- Per-session JSON chat history.
- Configurable system prompt and generation params.

Usage examples:
  # Interactive (Ollama, default):
  python local_llm_cli.py chat -m llama3.1

  # One-shot:
  python local_llm_cli.py ask "Explain Raft vs Paxos briefly." -m llama3.1

  # GPT4All:
  python local_llm_cli.py chat --backend gpt4all --model /path/to/YourModel.gguf

  # llama.cpp:
  python local_llm_cli.py chat --backend llamacpp --model /path/to/YourModel.gguf --ctx 4096

  # Save custom session history:
  python local_llm_cli.py chat -m llama3.1 --history ./my_session.json

"""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
from rich.text import Text

app = typer.Typer(add_completion=False)
console = Console()

# -------------------------------
# Configuration management
# -------------------------------

@dataclass
class Config:
    """Configuration settings loaded from config.json"""
    data: Dict = field(default_factory=dict)
    
    @classmethod
    def load(cls, config_path: Path = Path("config.json")) -> "Config":
        """Load configuration from JSON file"""
        config = cls()
        if config_path.exists():
            try:
                config.data = json.loads(config_path.read_text(encoding="utf-8"))
            except Exception as e:
                console.print(f"[yellow]Warning:[/] Could not load config file: {e}")
                config.data = {}
        else:
            console.print(f"[yellow]Warning:[/] Config file not found at {config_path}, using defaults")
            config.data = {}
        return config
    
    def get(self, key: str, default=None):
        """Get configuration value with dot notation (e.g., 'default.backend')"""
        keys = key.split('.')
        value = self.data
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value
    
    def get_backend_config(self, backend: str) -> Dict:
        """Get backend-specific configuration"""
        return self.get(f"backends.{backend}", {})
    
    def get_generation_preset(self, preset: str) -> Dict:
        """Get generation preset configuration"""
        return self.get(f"generation.presets.{preset}", {})

# Global config instance
config = Config.load()

# -------------------------------
# Data structures
# -------------------------------

Message = Dict[str, str]  # {"role": "system"|"user"|"assistant", "content": str}


@dataclass
class ChatHistory:
    path: Path
    messages: List[Message] = field(default_factory=list)

    def load(self) -> None:
        if self.path.exists():
            try:
                self.messages = json.loads(self.path.read_text(encoding="utf-8"))
            except Exception:
                console.print("[yellow]Warning:[/] history file exists but is unreadable; starting fresh.")
                self.messages = []

    def save(self) -> None:
        try:
            self.path.write_text(json.dumps(self.messages, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            console.print(f"[red]Failed to save history:[/] {e}")

    def add(self, role: str, content: str) -> None:
        self.messages.append({"role": role, "content": content})


# -------------------------------
# Backend interface + implementations
# -------------------------------

class Backend:
    """Abstract streaming chat interface."""
    def stream(self, messages: List[Message], **kwargs) -> Iterable[str]:
        raise NotImplementedError


class OllamaBackend(Backend):
    """
    Requires a running local Ollama server (usually installed as a service).
    POST /api/chat with stream=true and parse json lines incrementally.
    """
    def __init__(self, model: str, host: str = "http://localhost:11434"):
        self.model = model
        self.host = host.rstrip("/")
        # Lazy import to keep optional
        try:
            import requests  # noqa: F401
        except ImportError as e:
            raise RuntimeError("requests not installed. `python -m pip install requests`") from e

    def stream(self, messages: List[Message], **kwargs) -> Iterable[str]:
        import requests
        url = f"{self.host}/api/chat"
        # Map generic kwargs → Ollama options
        options = {}
        if "temperature" in kwargs and kwargs["temperature"] is not None:
            options["temperature"] = kwargs["temperature"]
        if "top_p" in kwargs and kwargs["top_p"] is not None:
            options["top_p"] = kwargs["top_p"]
        if "max_tokens" in kwargs and kwargs["max_tokens"] is not None:
            options["num_predict"] = kwargs["max_tokens"]
        if "ctx" in kwargs and kwargs["ctx"] is not None:
            options["num_ctx"] = kwargs["ctx"]

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "options": options or None,
        }

        with requests.post(url, json=payload, stream=True) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line:
                    continue
                try:
                    obj = json.loads(line.decode("utf-8"))
                except Exception:
                    continue
                if "message" in obj and "content" in obj["message"]:
                    yield obj["message"]["content"]
                if obj.get("done"):
                    break


class GPT4AllBackend(Backend):
    """
    Uses the gpt4all package. Provide a local .gguf model path or model name.
    Streaming via a token callback.
    """
    def __init__(self, model: str, ctx: Optional[int] = None):
        try:
            from gpt4all import GPT4All  # noqa: F401
        except ImportError as e:
            raise RuntimeError("gpt4all not installed. `python -m pip install gpt4all`") from e
        
        # Convert relative paths to absolute paths for GPT4All
        # GPT4All expects absolute paths for local files, otherwise it treats them as model names
        if model.endswith('.gguf') and not os.path.isabs(model):
            self.model_path = os.path.abspath(model)
        else:
            self.model_path = model  # may be name or absolute path
        
        self.ctx = ctx or 4096

    def stream(self, messages: List[Message], **kwargs) -> Iterable[str]:
        from gpt4all import GPT4All

        # Build a single prompt from chat messages.
        # (GPT4All has a chat interface too, but this keeps it generic.)
        def to_prompt(msgs: List[Message]) -> str:
            parts = []
            for m in msgs:
                role = m["role"]
                content = m["content"]
                if role == "system":
                    parts.append(f"[SYSTEM]\n{content}\n")
                elif role == "user":
                    parts.append(f"[USER]\n{content}\n")
                else:
                    parts.append(f"[ASSISTANT]\n{content}\n")
            parts.append("[ASSISTANT]\n")
            return "\n".join(parts)

        prompt = to_prompt(messages)

        temperature = kwargs.get("temperature", 0.7)
        top_p = kwargs.get("top_p", 0.95)
        max_tokens = kwargs.get("max_tokens", 512)
        # ctx is not directly applicable here

        model = GPT4All(self.model_path)
        buffer = []

        def cb(token_id: int, token: str) -> bool:
            buffer.append(token)
            return True  # continue

        # generate() streams via callback
        model.generate(
            prompt=prompt,
            max_tokens=max_tokens,
            temp=temperature,
            top_p=top_p,
            callback=cb,
        )
        yield from buffer


class LlamaCppBackend(Backend):
    """
    Uses llama-cpp-python. Provide a .gguf model path.
    """
    def __init__(self, model: str, ctx: Optional[int] = None):
        try:
            from llama_cpp import Llama  # noqa: F401
        except ImportError as e:
            raise RuntimeError("llama-cpp-python not installed. `python -m pip install llama-cpp-python`") from e
        self.model_path = model
        self.ctx = ctx or 4096
        from llama_cpp import Llama
        self.llm = Llama(model_path=self.model_path, n_ctx=self.ctx)

    def stream(self, messages: List[Message], **kwargs) -> Iterable[str]:
        temperature = kwargs.get("temperature", 0.7)
        top_p = kwargs.get("top_p", 0.95)
        max_tokens = kwargs.get("max_tokens", 512)

        # llama.cpp supports chat format
        out_iter = self.llm.create_chat_completion(
            messages=messages,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            stream=True,
        )
        for chunk in out_iter:
            delta = chunk.get("choices", [{}])[0].get("delta", {})
            content = delta.get("content")
            if content:
                yield content


# -------------------------------
# Helpers
# -------------------------------

def pick_backend(backend: str, model: str, ctx: Optional[int]) -> Backend:
    b = backend.lower()
    if b == "ollama":
        return OllamaBackend(model=model)
    elif b == "gpt4all":
        return GPT4AllBackend(model=model)
    elif b in ("llamacpp", "llama.cpp"):
        return LlamaCppBackend(model=model, ctx=ctx)
    else:
        raise typer.BadParameter(f"Unknown backend: {backend}. Choose from: ollama | gpt4all | llamacpp")


def ensure_system_prompt(history: ChatHistory, system_prompt: Optional[str]) -> None:
    if system_prompt:
        # If there's already a system message, replace it; else prepend it.
        existing_idx = next((i for i, m in enumerate(history.messages) if m.get("role") == "system"), None)
        if existing_idx is not None:
            history.messages[existing_idx] = {"role": "system", "content": system_prompt}
        else:
            history.messages.insert(0, {"role": "system", "content": system_prompt})


def print_welcome(model: str, backend: str, history_path: Path) -> None:
    title = Text("Local LLM CLI", style="bold cyan")
    body = Text()
    body.append(f"Backend: ", style="bold")
    body.append(backend)
    body.append("\nModel: ", style="bold")
    body.append(model)
    body.append("\nHistory: ", style="bold")
    body.append(str(history_path))
    console.print(Panel(body, title=title))


def show_model_selection_menu() -> tuple[str, str]:
    """Interactive model selection menu"""
    from rich.prompt import Confirm
    import os
    
    console.print("\n[bold cyan]🚀 Local LLM CLI - Model Selection[/bold cyan]")
    
    # Scan for available models
    models_dir = Path("./models")
    available_models = []
    
    if models_dir.exists():
        for model_file in models_dir.glob("*.gguf"):
            size_gb = model_file.stat().st_size / (1024**3)
            available_models.append({
                "name": model_file.name,
                "path": str(model_file),
                "size": f"{size_gb:.1f}GB"
            })
    
    # Create models table
    if available_models:
        table = Table(title="Available Local Models", show_header=True, header_style="bold magenta")
        table.add_column("#", style="dim", width=3)
        table.add_column("Model", style="cyan")
        table.add_column("Size", style="green", justify="right")
        table.add_column("Type", style="yellow")
        
        for i, model in enumerate(available_models, 1):
            model_type = "7B Instruct" if "7b" in model["name"].lower() else "Other"
            if "mistral" in model["name"].lower():
                model_type = "Mistral " + model_type
            elif "llama" in model["name"].lower():
                model_type = "Llama " + model_type
            elif "zephyr" in model["name"].lower():
                model_type = "Zephyr " + model_type
            elif "code" in model["name"].lower():
                model_type = "Code " + model_type
                
            table.add_row(str(i), model["name"], model["size"], model_type)
        
        console.print(table)
        
        # Model selection
        while True:
            try:
                choice = Prompt.ask(
                    f"\n[bold]Select a model[/bold] [dim](1-{len(available_models)})[/dim]",
                    default="1"
                )
                model_idx = int(choice) - 1
                if 0 <= model_idx < len(available_models):
                    selected_model = available_models[model_idx]["path"]
                    break
                else:
                    console.print(f"[red]Please enter a number between 1 and {len(available_models)}[/red]")
            except ValueError:
                console.print("[red]Please enter a valid number[/red]")
    else:
        console.print("[yellow]No GGUF models found in ./models/ directory[/yellow]")
        console.print("You can download models using the commands in model_guide.md")
        selected_model = Prompt.ask("Enter model path manually", default="./models/mistral-7b-instruct-v0.2.Q4_K_M.gguf")
    
    # Backend selection
    console.print(f"\n[bold]Selected model:[/bold] {Path(selected_model).name}")
    
    backend_table = Table(title="Available Backends", show_header=True, header_style="bold magenta")
    backend_table.add_column("#", style="dim", width=3)
    backend_table.add_column("Backend", style="cyan")
    backend_table.add_column("Best For", style="green")
    backend_table.add_column("Notes", style="yellow")
    
    backends = [
        ("llamacpp", "GGUF models, Apple Silicon", "Metal acceleration, best performance"),
        ("gpt4all", "GGUF models, cross-platform", "Good compatibility, easy setup"),
        ("ollama", "Ollama models", "Requires Ollama server running")
    ]
    
    for i, (name, best_for, notes) in enumerate(backends, 1):
        backend_table.add_row(str(i), name, best_for, notes)
    
    console.print(backend_table)
    
    while True:
        try:
            backend_choice = Prompt.ask(
                f"\n[bold]Select backend[/bold] [dim](1-{len(backends)})[/dim]",
                default="1"
            )
            backend_idx = int(backend_choice) - 1
            if 0 <= backend_idx < len(backends):
                selected_backend = backends[backend_idx][0]
                break
            else:
                console.print(f"[red]Please enter a number between 1 and {len(backends)}[/red]")
        except ValueError:
            console.print("[red]Please enter a valid number[/red]")
    
    return selected_model, selected_backend


def show_generation_options_menu() -> dict:
    """Interactive generation options menu"""
    from rich.prompt import Prompt, Confirm
    
    console.print(f"\n[bold cyan]⚙️  Generation Settings[/bold cyan]")
    
    # Preset selection
    presets_table = Table(title="Generation Presets", show_header=True, header_style="bold magenta")
    presets_table.add_column("#", style="dim", width=3)
    presets_table.add_column("Preset", style="cyan")
    presets_table.add_column("Temperature", style="green", justify="center")
    presets_table.add_column("Best For", style="yellow")
    
    presets = [
        ("balanced", "0.7", "General conversation, balanced responses"),
        ("creative", "1.2", "Creative writing, varied responses"),
        ("focused", "0.3", "Precise answers, factual responses"),
        ("coding", "0.1", "Programming tasks, code generation"),
        ("custom", "?", "Set your own parameters")
    ]
    
    for i, (name, temp, description) in enumerate(presets, 1):
        presets_table.add_row(str(i), name.title(), temp, description)
    
    console.print(presets_table)
    
    while True:
        try:
            preset_choice = Prompt.ask(
                f"\n[bold]Select generation preset[/bold] [dim](1-{len(presets)})[/dim]",
                default="1"
            )
            preset_idx = int(preset_choice) - 1
            if 0 <= preset_idx < len(presets):
                selected_preset = presets[preset_idx][0]
                break
            else:
                console.print(f"[red]Please enter a number between 1 and {len(presets)}[/red]")
        except ValueError:
            console.print("[red]Please enter a valid number[/red]")
    
    # Get preset values or custom values
    if selected_preset == "custom":
        console.print("\n[bold]Custom Settings:[/bold]")
        temperature = float(Prompt.ask("Temperature (0.0-2.0)", default="0.7"))
        top_p = float(Prompt.ask("Top-p (0.0-1.0)", default="0.95"))
        max_tokens = int(Prompt.ask("Max tokens", default="512"))
        ctx = int(Prompt.ask("Context window", default="4096"))
    else:
        preset_config = config.get_generation_preset(selected_preset)
        temperature = preset_config.get("temperature", 0.7)
        top_p = preset_config.get("top_p", 0.95)
        max_tokens = preset_config.get("max_tokens", 512)
        ctx = 4096
    
    # System prompt
    use_custom_system = Confirm.ask("\nUse custom system prompt?", default=False)
    if use_custom_system:
        system_prompt = Prompt.ask("System prompt", default="You are a helpful assistant.")
    else:
        system_prompt = None
    
    return {
        "preset": selected_preset,
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
        "ctx": ctx,
        "system_prompt": system_prompt
    }


def manage_context_window(messages: List[Message], backend_name: str, max_tokens: int = 2048) -> List[Message]:
    """
    Manage context window by truncating old messages if needed.
    Keeps system prompt and recent conversation within token limit.
    """
    if not messages:
        return messages
    
    # For GPT4All, use a conservative token limit
    if backend_name.lower() == "gpt4all":
        max_tokens = 1500  # Conservative limit to leave room for response
    
    # Simple token estimation (rough approximation: 1 token ≈ 4 characters)
    def estimate_tokens(text: str) -> int:
        return len(text) // 4
    
    # Always keep system prompt if it exists
    system_msg = next((m for m in messages if m["role"] == "system"), None)
    other_messages = [m for m in messages if m["role"] != "system"]
    
    # Calculate tokens
    system_tokens = estimate_tokens(system_msg["content"]) if system_msg else 0
    available_tokens = max_tokens - system_tokens - 100  # Reserve 100 tokens for response
    
    if available_tokens <= 0:
        # System prompt too long, just return it
        return [system_msg] if system_msg else []
    
    # Keep recent messages within token limit
    kept_messages = []
    current_tokens = 0
    
    # Work backwards from most recent messages
    for msg in reversed(other_messages):
        msg_tokens = estimate_tokens(msg["content"])
        if current_tokens + msg_tokens <= available_tokens:
            kept_messages.insert(0, msg)
            current_tokens += msg_tokens
        else:
            break
    
    # Combine system prompt with kept messages
    result = []
    if system_msg:
        result.append(system_msg)
    result.extend(kept_messages)
    
    return result


def stream_and_render(bk: Backend, history: ChatHistory, gen_kwargs: Dict, backend_name: str = "") -> str:
    """Send history to backend, stream assistant reply, return final text."""
    # Manage context window for backends with limited context
    messages_to_send = history.messages
    if backend_name.lower() == "gpt4all":
        messages_to_send = manage_context_window(history.messages, backend_name)
        if len(messages_to_send) < len(history.messages):
            console.print("[yellow]Note: Truncated chat history to fit context window[/yellow]")
    
    chunks: List[str] = []
    
    # Show thinking status briefly, then clear it for clean output
    with console.status("[bold green]Thinking...") as status:
        # Start the stream
        stream_iter = bk.stream(messages_to_send, **gen_kwargs)
        first_token = True
        
        for token in stream_iter:
            # Clear the status on first token to show clean output
            if first_token:
                status.stop()
                console.print("\n[bold cyan]Assistant:[/] ", end="")
                first_token = False
            
            chunks.append(token)
            console.print(token, end="", soft_wrap=True, highlight=False)
            sys.stdout.flush()
            # Light throttle for nicer rendering on very fast backends
            time.sleep(0.001)
    
    console.print("\n")  # newline after response
    return "".join(chunks)


# -------------------------------
# CLI Commands
# -------------------------------

@app.command(help="Ask a single question and print the answer.")
def ask(
    prompt: str = typer.Argument(..., help="Your prompt/question."),
    model: Optional[str] = typer.Option(None, "--model", "-m", help="Model name or path (depends on backend)."),
    backend: Optional[str] = typer.Option(None, "--backend", "-b", help="ollama | gpt4all | llamacpp"),
    system: Optional[str] = typer.Option(None, "--system", help="Optional system prompt."),
    history: Optional[Path] = typer.Option(None, "--history", help="Path to a JSON history file (created if missing)."),
    temperature: Optional[float] = typer.Option(None, "--temperature", "-t", min=0.0, max=2.0),
    top_p: Optional[float] = typer.Option(None, "--top-p", min=0.0, max=1.0),
    max_tokens: Optional[int] = typer.Option(None, "--max-tokens", "-T"),
    ctx: Optional[int] = typer.Option(None, "--ctx", help="Context window (llama.cpp, Ollama option passthrough)."),
    preset: Optional[str] = typer.Option(None, "--preset", help="Use generation preset (creative, balanced, focused, coding)."),
):
    # Apply configuration defaults
    backend = backend or config.get("default.backend", "ollama")
    backend_config = config.get_backend_config(backend)
    
    # Determine model based on backend if not specified
    if model is None:
        model = backend_config.get("default_model") or config.get("default.model", "llama3.1")
    
    # Apply preset if specified
    if preset:
        preset_config = config.get_generation_preset(preset)
        temperature = temperature if temperature is not None else preset_config.get("temperature")
        top_p = top_p if top_p is not None else preset_config.get("top_p")
        max_tokens = max_tokens if max_tokens is not None else preset_config.get("max_tokens")
    
    # Apply remaining defaults
    temperature = temperature if temperature is not None else config.get("default.temperature", 0.7)
    top_p = top_p if top_p is not None else config.get("default.top_p", 0.95)
    max_tokens = max_tokens if max_tokens is not None else config.get("default.max_tokens", 512)
    ctx = ctx if ctx is not None else config.get("default.ctx", 4096)
    system = system or config.get("default.system_prompt")
    
    hist_path = history or Path(config.get("default.oneshot_history_file", ".chat_history_oneshot.json"))
    hist = ChatHistory(hist_path)
    hist.load()
    ensure_system_prompt(hist, system)
    hist.add("user", prompt)

    bk = pick_backend(backend, model, ctx)
    print_welcome(model, backend, hist_path)

    reply = stream_and_render(
        bk,
        hist,
        gen_kwargs={"temperature": temperature, "top_p": top_p, "max_tokens": max_tokens, "ctx": ctx},
        backend_name=backend,
    )
    hist.add("assistant", reply)
    hist.save()


@app.command(help="Start an interactive chat session (REPL).")
def chat(
    model: Optional[str] = typer.Option(None, "--model", "-m", help="Model name or path (depends on backend)."),
    backend: Optional[str] = typer.Option(None, "--backend", "-b", help="ollama | gpt4all | llamacpp"),
    system: Optional[str] = typer.Option(None, "--system", help="Optional system prompt."),
    history: Optional[Path] = typer.Option(None, "--history", help="History file path."),
    temperature: Optional[float] = typer.Option(None, "--temperature", "-t", min=0.0, max=2.0),
    top_p: Optional[float] = typer.Option(None, "--top-p", min=0.0, max=1.0),
    max_tokens: Optional[int] = typer.Option(None, "--max-tokens", "-T"),
    ctx: Optional[int] = typer.Option(None, "--ctx", help="Context window (llama.cpp, Ollama option passthrough)."),
    preset: Optional[str] = typer.Option(None, "--preset", help="Use generation preset (creative, balanced, focused, coding)."),
    interactive: bool = typer.Option(True, "--interactive/--no-interactive", help="Show interactive setup menus when model/backend not specified."),
):
    # Show interactive menus if no model/backend specified and interactive mode is enabled
    if interactive and (model is None or backend is None):
        # Show model selection menu
        if model is None or backend is None:
            selected_model, selected_backend = show_model_selection_menu()
            model = model or selected_model
            backend = backend or selected_backend
        
        # Show generation options menu if no preset/params specified
        if (preset is None and temperature is None and top_p is None and 
            max_tokens is None and system is None):
            gen_options = show_generation_options_menu()
            preset = gen_options["preset"]
            temperature = gen_options["temperature"]
            top_p = gen_options["top_p"]
            max_tokens = gen_options["max_tokens"]
            ctx = gen_options["ctx"]
            if gen_options["system_prompt"]:
                system = gen_options["system_prompt"]
    
    # Apply configuration defaults
    backend = backend or config.get("default.backend", "ollama")
    backend_config = config.get_backend_config(backend)
    
    # Determine model based on backend if not specified
    if model is None:
        model = backend_config.get("default_model") or config.get("default.model", "llama3.1")
    
    # Apply preset if specified
    if preset:
        preset_config = config.get_generation_preset(preset)
        temperature = temperature if temperature is not None else preset_config.get("temperature")
        top_p = top_p if top_p is not None else preset_config.get("top_p")
        max_tokens = max_tokens if max_tokens is not None else preset_config.get("max_tokens")
    
    # Apply remaining defaults
    temperature = temperature if temperature is not None else config.get("default.temperature", 0.7)
    top_p = top_p if top_p is not None else config.get("default.top_p", 0.95)
    max_tokens = max_tokens if max_tokens is not None else config.get("default.max_tokens", 512)
    ctx = ctx if ctx is not None else config.get("default.ctx", 4096)
    system = system or config.get("default.system_prompt", "You are a concise, helpful assistant.")
    
    hist_path = history or Path(config.get("default.history_file", ".chat_history.json"))
    hist = ChatHistory(hist_path)
    hist.load()
    ensure_system_prompt(hist, system)

    bk = pick_backend(backend, model, ctx)
    print_welcome(model, backend, hist_path)

    console.print(Markdown("_Type `:help` for commands. Press Ctrl+C or Ctrl+D to exit._"))

    while True:
        try:
            user_input = Prompt.ask("[bold magenta]You[/]")
        except (KeyboardInterrupt, EOFError):
            console.print("\n[cyan]Bye![/]")
            break

        if not user_input.strip():
            continue

        # Commands
        if user_input.strip() == ":help":
            console.print(
                Markdown(
                    """
**Commands**
- `:help` — show this help
- `:clear` — clear history (keeps system prompt)
- `:show` — show last assistant reply again
- `:save` — write history to disk now
- `:preset <name>` — apply generation preset (creative, balanced, focused, coding)
"""
                )
            )
            continue

        if user_input.strip() == ":clear":
            system_msg = next((m for m in hist.messages if m["role"] == "system"), None)
            hist.messages = []
            if system_msg:
                hist.messages.append(system_msg)
            console.print("[yellow]History cleared (kept system prompt).[/]")
            continue

        if user_input.strip() == ":save":
            hist.save()
            console.print("[green]History saved.[/]")
            continue

        if user_input.strip() == ":show":
            last = next((m for m in reversed(hist.messages) if m["role"] == "assistant"), None)
            if last:
                console.print(Panel(last["content"], title="Assistant (last)"))
            else:
                console.print("[yellow]No assistant replies yet.[/]")
            continue

        # Preset command
        if user_input.strip().startswith(":preset "):
            preset_name = user_input.strip().split(" ", 1)[1]
            preset_config = config.get_generation_preset(preset_name)
            if preset_config:
                temperature = preset_config.get("temperature", temperature)
                top_p = preset_config.get("top_p", top_p)
                max_tokens = preset_config.get("max_tokens", max_tokens)
                console.print(f"[green]Applied preset '{preset_name}': temp={temperature}, top_p={top_p}, max_tokens={max_tokens}[/]")
            else:
                console.print(f"[red]Unknown preset '{preset_name}'. Available: creative, balanced, focused, coding[/]")
            continue

        # Normal user turn
        hist.add("user", user_input)
        reply = stream_and_render(
            bk,
            hist,
            gen_kwargs={"temperature": temperature, "top_p": top_p, "max_tokens": max_tokens, "ctx": ctx},
            backend_name=backend,
        )
        hist.add("assistant", reply)
        hist.save()


if __name__ == "__main__":
    app()
