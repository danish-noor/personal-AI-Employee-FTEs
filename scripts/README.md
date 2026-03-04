# AI Employee Scripts

Python scripts for the Personal AI Employee (Bronze Tier).

## Quick Start

### 1. Install Dependencies

```bash
cd scripts
pip install -r requirements.txt
```

### 2. Test the Filesystem Watcher

The filesystem watcher monitors a "drop folder" for new files. When you drop a file, it creates an action file for Claude Code to process.

```bash
# Start the watcher (uses default vault path)
python filesystem_watcher.py

# Or specify custom paths
python filesystem_watcher.py /path/to/vault /path/to/drop_folder
```

### 3. Test the Orchestrator

The orchestrator monitors folders and can trigger Claude Code.

```bash
# Start the orchestrator
python orchestrator.py

# Or with auto-process mode
python orchestrator.py --auto
```

## File Structure

```
scripts/
├── base_watcher.py          # Abstract base class for all watchers
├── filesystem_watcher.py    # Monitors drop folder for new files
├── orchestrator.py          # Master process, triggers Claude Code
└── requirements.txt         # Python dependencies
```

## Testing the Bronze Tier Workflow

### Step 1: Start the Filesystem Watcher

```bash
python filesystem_watcher.py
```

This creates and monitors the drop folder at `vault/Inbox/Drop/`.

### Step 2: Drop a Test File

Copy any file (document, image, etc.) into:
```
vault/Inbox/Drop/your_test_file.txt
```

The watcher will:
1. Detect the new file
2. Copy it to `vault/Needs_Action/`
3. Create a `.md` metadata file

### Step 3: Process with Qwen Code

```bash
qwen --prompt "Process all items in the /Needs_Action folder. Check Company_Handbook.md for rules."
```

### Step 4: Verify Results

Check:
- `vault/Done/` - Processed items
- `vault/Dashboard.md` - Updated status
- `vault/Logs/` - Action logs

## Watcher Architecture

All watchers follow this pattern:

```python
class BaseWatcher:
    def check_for_updates() -> list:
        """Return list of new items to process"""
        pass
    
    def create_action_file(item) -> Path:
        """Create .md file in Needs_Action folder"""
        pass
    
    def run():
        """Main loop - runs indefinitely"""
        while True:
            items = check_for_updates()
            for item in items:
                create_action_file(item)
            time.sleep(check_interval)
```

## Configuration

### Environment Variables

```bash
# Optional: Enable dry-run mode (no real actions)
export DRY_RUN=true

# Optional: Custom log level
export LOG_LEVEL=DEBUG
```

## Troubleshooting

### Watcher not detecting files

1. Check the drop folder path: `vault/Inbox/Drop/`
2. Ensure file is not a `.md` file (those are ignored)
3. Check logs in `vault/Logs/`

### Qwen Code not found

Install Qwen Code or ensure it's in your PATH.

## Next Steps (Silver Tier)

After mastering the Bronze Tier:

1. **Gmail Watcher** - Monitor Gmail for new emails
2. **WhatsApp Watcher** - Monitor WhatsApp Web for messages
3. **MCP Server** - Enable Claude to send emails
4. **Approval Workflow** - Human-in-the-loop for sensitive actions

## Resources

- [Main Documentation](../Personal AI Employee Hackathon 0_ Building Autonomous FTEs in 2026.md)
- [Company Handbook](../vault/Company_Handbook.md)
- [Business Goals](../vault/Business_Goals.md)
