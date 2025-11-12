
# StynSecure

StynSecure is a single-file Python CLI tool that bundles two utilities in one:

1. **Tool 1 — Code Obfuscator**: A simple, configurable obfuscator for JavaScript, Python, and Lua source code. Offers identifier mangling, string extraction (with runtime decoders), control-flow flattening (lightweight), dead-code insertion, and minification (best-effort). For JavaScript it will use `slimit` if installed; otherwise it falls back to regex-based methods. For Python it uses the `ast` module and will use `astor` if installed to regenerate source code. Lua support uses regex-based techniques.

2. **Tool 2 — Custom Encoder/Decoder**: Encode arbitrary text or files into a custom base encoding that uses a randomized alphabet. Optionally compresses payloads with gzip before encoding. The randomized alphabet and flags are embedded in the encoded payload so decoding is self-contained.

---

## Files in this ZIP

- `StynSecure.py` — the complete single-file CLI application.
- `README.md` — this README.

## Requirements

- Python 3.7+
- Install required packages (recommended inside a virtualenv):

```bash
pip install prompt_toolkit colorama
# Optional (improves JS and Python handling):
pip install slimit astor
```

> Note: `slimit` helps with JavaScript minification/mangling. `astor` helps reconstruct Python source from ASTs after renaming. If optional packages are not installed, StynSecure will fall back to regex-based methods.

## Running

```bash
python3 StynSecure.py
```

This launches an interactive terminal UI (uses `prompt_toolkit`) with a simple menu to choose either the Code Obfuscator or the Encoder/Decoder.

## Tool 1 — Code Obfuscator

### Supported languages
- JavaScript
- Python
- Lua

### Available options (selectable via checkboxes)
- **Identifier mangling** — rename variables and functions to randomized identifiers (best-effort).
- **String extraction & encoding** — strings are replaced with runtime decoding calls and the encoded strings are embedded in a decoder table.
- **Control-flow flattening** — lightweight flattening implemented by executing code fragments from a dispatcher (best-effort; may not preserve behavior for very dynamic code).
- **Dead code insertion** — append small irrelevant functions or variables to confuse readers.
- **Minification** — remove comments and extra whitespace (best-effort).

### How to use
1. Choose **Tool 1 — Code Obfuscator** from the main menu.
2. Select your language.
3. Pick one or more obfuscation options using the checkboxes.
4. Provide a source file path (or paste source text when prompted).
5. Choose whether to save the obfuscated output to a file or print it to the console.

**Notes & limitations**
- This obfuscator is *educational / light-weight*. It attempts to preserve functionality but complex code (especially code relying on reflection, `eval`, dynamic attribute access, or metaprogramming) may break.
- For JavaScript, having `slimit` installed improves mangling/minification. If missing, the tool uses regex-based renaming which is more error-prone.
- For Python, `ast` is used to rename identifiers; installing `astor` improves source reconstruction. Without `astor` the tool attempts to use `ast.unparse` (Python 3.9+) or falls back to text-based heuristics.

## Tool 2 — Custom Encoder/Decoder

The encoder takes a binary/text payload and performs the following steps:
1. Optionally compresses the payload with gzip.
2. Base64-encodes the (possibly compressed) bytes.
3. Substitutes the standard base64 alphabet with a randomized custom alphabet (embedded in the payload header).

The payload format looks like:

```
{"alpha":'<random_alphabet>',"comp":True}:::<encoded-data>
```

### Encode example

- Choose **Tool 2** → **Encode**.
- Choose to input from file or paste text.
- Choose whether to enable gzip compression.
- Save the encoded payload to a file or copy it from the UI.

### Decode example

- Choose **Tool 2** → **Decode**.
- Provide the encoded payload (file or paste).
- The tool reads the embedded alphabet and compression flag and returns the decoded data.

## Error handling

The CLI attempts to handle invalid input gracefully and will show errors using dialogs. However, because the obfuscator uses heuristics and limited parsing for some languages, certain inputs may cause exceptions or produce broken output.

If you encounter issues, please verify the input code is syntactically valid, and consider installing the optional packages (`slimit`, `astor`) for improved behavior.

## Design notes & maintainability

- The project is intentionally contained in a single file (`StynSecure.py`) to meet the user's packaging requirement.
- The code contains comments and is organized into sections (helpers, obfuscation, encoder/decoder, CLI) for ease of navigation.

## Security & ethics

- Code obfuscation can be used legitimately (protecting intellectual property) or maliciously (hiding malware). Use responsibly and in accordance with laws and policies.