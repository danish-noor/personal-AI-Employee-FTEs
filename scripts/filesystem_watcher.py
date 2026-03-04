"""
Filesystem Watcher - Monitors a drop folder for new files.

This watcher monitors a designated "drop folder" for new files. When a file
is added, it copies the file to the Needs_Action folder and creates a
corresponding .md metadata file for Claude Code to process.

This is the simplest watcher to set up and test for the Bronze Tier.

Usage:
    python filesystem_watcher.py /path/to/vault /path/to/drop_folder

Or with defaults:
    python filesystem_watcher.py
"""

import sys
import shutil
import time
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from base_watcher import BaseWatcher

# Import watchdog if available, otherwise use polling
try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler, FileCreatedEvent
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False
    print("Note: watchdog not installed. Using polling mode instead.")
    print("Install with: pip install watchdog")


class DropFolderHandler(FileSystemEventHandler):
    """Handle file system events for the drop folder."""
    
    def __init__(self, watcher: 'FilesystemWatcher'):
        self.watcher = watcher
        self.logger = watcher.logger
    
    def on_created(self, event):
        """Called when a file or directory is created."""
        if event.is_directory:
            return
        
        self.logger.info(f'File created: {event.src_path}')
        self.watcher.process_file(Path(event.src_path))


class FilesystemWatcher(BaseWatcher):
    """
    Watcher that monitors a drop folder for new files.
    
    When a file is detected:
    1. Copy file to Needs_Action folder
    2. Create .md metadata file with file details
    3. Log the action
    """
    
    def __init__(self, vault_path: str, drop_folder: Optional[str] = None, 
                 check_interval: int = 30):
        """
        Initialize the filesystem watcher.
        
        Args:
            vault_path: Path to the Obsidian vault root
            drop_folder: Path to the drop folder (default: vault/Inbox/Drop)
            check_interval: Seconds between checks (default: 30)
        """
        super().__init__(vault_path, check_interval)
        
        # Setup drop folder
        if drop_folder:
            self.drop_folder = Path(drop_folder)
        else:
            self.drop_folder = self.vault_path / 'Inbox' / 'Drop'
        
        self.drop_folder.mkdir(parents=True, exist_ok=True)
        
        # Track processed files by path and modified time
        self.processed_files: Dict[Path, float] = {}
        
        self.logger.info(f'Drop folder: {self.drop_folder}')
    
    def check_for_updates(self) -> List[Path]:
        """
        Check for new files in the drop folder.
        
        Returns:
            List of new file paths to process
        """
        new_files = []
        
        if not self.drop_folder.exists():
            self.logger.warning(f'Drop folder does not exist: {self.drop_folder}')
            return new_files
        
        # Scan all files in drop folder
        for filepath in self.drop_folder.iterdir():
            if filepath.is_file() and not filepath.suffix == '.md':
                # Check if this is a new file
                try:
                    mtime = filepath.stat().st_mtime
                    
                    if filepath not in self.processed_files:
                        # New file detected
                        new_files.append(filepath)
                        self.processed_files[filepath] = mtime
                        self.logger.info(f'New file detected: {filepath.name}')
                    
                except OSError as e:
                    self.logger.error(f'Error accessing file {filepath}: {e}')
        
        return new_files
    
    def process_file(self, filepath: Path):
        """
        Process a single file (called by watchdog handler or polling).
        
        Args:
            filepath: Path to the file to process
        """
        if filepath.is_file() and not filepath.suffix == '.md':
            self.create_action_file(filepath)
    
    def create_action_file(self, filepath: Path) -> Optional[Path]:
        """
        Create an action file for the dropped file.
        
        This copies the file to Needs_Action and creates a .md metadata file.
        
        Args:
            filepath: Path to the source file
            
        Returns:
            Path to created .md file, or None if failed
        """
        try:
            # Generate safe filename
            safe_name = self.sanitize_filename(filepath.name)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            # Copy file to Needs_Action
            dest_path = self.needs_action / f'FILE_{timestamp}_{safe_name}'
            shutil.copy2(filepath, dest_path)
            
            self.logger.info(f'Copied file to: {dest_path.name}')
            
            # Get file info
            file_size = filepath.stat().st_size
            file_type = filepath.suffix.lower().replace('.', '')
            
            # Create metadata .md file
            md_path = dest_path.with_suffix('.md')
            
            content = f'''{self.generate_frontmatter(
                item_type='file_drop',
                original_name=f'"{filepath.name}"',
                file_type=file_type,
                size=file_size
            )}

# File Drop for Processing

## Original File
- **Name:** {filepath.name}
- **Type:** {file_type.upper()}
- **Size:** {self._format_size(file_size)}
- **Created:** {datetime.fromtimestamp(filepath.stat().st_ctime).isoformat()}

## Instructions
This file was dropped into the AI Employee drop folder for processing.

## Suggested Actions
- [ ] Review file contents
- [ ] Categorize and tag
- [ ] Take appropriate action
- [ ] Move to /Done when complete

## Notes
```
Add your notes here...
```
'''
            
            md_path.write_text(content, encoding='utf-8')
            self.logger.info(f'Created metadata file: {md_path.name}')
            
            return md_path
            
        except Exception as e:
            self.logger.error(f'Error creating action file: {e}', exc_info=True)
            return None
    
    def _format_size(self, size_bytes: int) -> str:
        """Format file size in human-readable format."""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024:
                return f'{size_bytes:.1f} {unit}'
            size_bytes /= 1024
        return f'{size_bytes:.1f} TB'
    
    def run_with_watchdog(self):
        """Run using watchdog for real-time file monitoring."""
        if not WATCHDOG_AVAILABLE:
            self.logger.warning('Watchdog not available, falling back to polling')
            return self.run()
        
        self.logger.info('Starting FilesystemWatcher with watchdog (real-time)')
        
        event_handler = DropFolderHandler(self)
        observer = Observer()
        observer.schedule(event_handler, str(self.drop_folder), recursive=False)
        observer.start()
        
        self.logger.info(f'Watching folder: {self.drop_folder}')
        
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            observer.stop()
            self.logger.info('FilesystemWatcher stopped')
        
        observer.join()


def main():
    """Main entry point for running the watcher."""
    # Parse arguments
    if len(sys.argv) >= 2:
        vault_path = sys.argv[1]
    else:
        # Default: look for vault in parent directory
        vault_path = str(Path(__file__).parent.parent / 'vault')
    
    if len(sys.argv) >= 3:
        drop_folder = sys.argv[2]
    else:
        drop_folder = None
    
    # Verify vault exists
    if not Path(vault_path).exists():
        print(f'Error: Vault path does not exist: {vault_path}')
        print('Usage: python filesystem_watcher.py /path/to/vault [/path/to/drop_folder]')
        sys.exit(1)
    
    # Create and run watcher
    watcher = FilesystemWatcher(vault_path, drop_folder)
    
    print(f'\n[FILE] Filesystem Watcher Started')
    print(f'   Vault: {vault_path}')
    print(f'   Drop Folder: {watcher.drop_folder}')
    print(f'   Monitoring for new files...')
    print(f'\n   Press Ctrl+C to stop\n')
    
    # Try watchdog first, fall back to polling
    if WATCHDOG_AVAILABLE:
        watcher.run_with_watchdog()
    else:
        watcher.run()


if __name__ == '__main__':
    main()
