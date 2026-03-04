"""
Orchestrator - Master process for the AI Employee.

The orchestrator:
1. Monitors the Needs_Action folder for new items
2. Triggers Qwen Code to process pending items
3. Updates the Dashboard with current status
4. Manages the overall workflow

For Bronze Tier: Simple polling-based orchestrator that triggers Qwen Code
when new items are detected in /Needs_Action.

Usage:
    python orchestrator.py /path/to/vault

Or with defaults:
    python orchestrator.py
"""

import sys
import subprocess
import time
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Dict
import re


class Orchestrator:
    """
    Main orchestrator for the AI Employee system.

    Coordinates between watchers, Qwen Code, and the Dashboard.
    """

    def __init__(self, vault_path: str, check_interval: int = 30,
                 auto_process: bool = False):
        """
        Initialize the orchestrator.

        Args:
            vault_path: Path to the Obsidian vault root
            check_interval: Seconds between checks (default: 30)
            auto_process: Whether to auto-trigger Qwen Code (default: False)
        """
        self.vault_path = Path(vault_path)
        self.check_interval = check_interval
        self.auto_process = auto_process
        
        # Folder paths
        self.needs_action = self.vault_path / 'Needs_Action'
        self.in_progress = self.vault_path / 'In_Progress'
        self.done = self.vault_path / 'Done'
        self.pending_approval = self.vault_path / 'Pending_Approval'
        self.approved = self.vault_path / 'Approved'
        self.logs = self.vault_path / 'Logs'
        self.dashboard = self.vault_path / 'Dashboard.md'
        
        # Ensure directories exist
        for folder in [self.needs_action, self.in_progress, self.done, 
                       self.pending_approval, self.approved, self.logs]:
            folder.mkdir(parents=True, exist_ok=True)
        
        # Setup logging
        self._setup_logging()
        
        self.logger.info(f'Orchestrator initialized')
        self.logger.info(f'Vault: {self.vault_path}')
        self.logger.info(f'Auto-process: {self.auto_process}')
    
    def _setup_logging(self):
        """Setup logging configuration."""
        log_file = self.logs / f'orchestrator_{datetime.now().strftime("%Y%m%d")}.log'
        
        self.logger = logging.getLogger('Orchestrator')
        self.logger.setLevel(logging.DEBUG)
        
        # File handler
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        
        # Formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
    
    def count_pending_items(self) -> Dict[str, int]:
        """
        Count items in various states.
        
        Returns:
            Dictionary with counts for each folder
        """
        counts = {
            'needs_action': 0,
            'in_progress': 0,
            'pending_approval': 0,
            'approved': 0,
            'done_today': 0,
        }
        
        try:
            # Count .md files in each folder
            counts['needs_action'] = len(list(self.needs_action.glob('*.md')))
            counts['in_progress'] = len(list(self.in_progress.glob('*.md')))
            counts['pending_approval'] = len(list(self.pending_approval.glob('*.md')))
            counts['approved'] = len(list(self.approved.glob('*.md')))
            
            # Count today's completed items
            today = datetime.now().strftime('%Y-%m-%d')
            for f in self.done.glob('*.md'):
                try:
                    content = f.read_text()
                    if today in content:
                        counts['done_today'] += 1
                except:
                    pass
                    
        except Exception as e:
            self.logger.error(f'Error counting items: {e}')
        
        return counts
    
    def update_dashboard(self):
        """
        Update the Dashboard.md with current status.
        """
        try:
            if not self.dashboard.exists():
                self.logger.warning('Dashboard.md not found')
                return
            
            counts = self.count_pending_items()
            
            # Read current dashboard
            content = self.dashboard.read_text(encoding='utf-8')

            # Update status table
            pending = counts['needs_action']
            approval = counts['pending_approval']
            done_today = counts['done_today']
            
            # Determine status text
            pending_status = 'Red' if pending > 5 else 'Yellow' if pending > 0 else 'Green'
            approval_status = 'Yellow' if approval > 0 else 'Green'
            done_status = 'Green' if done_today > 0 else 'None yet'

            # Update Quick Status section - line by line replacement
            lines = content.split('\n')
            for i, line in enumerate(lines):
                if '| **Pending Actions** |' in line:
                    lines[i] = f'| **Pending Actions** | {pending} | {pending_status} |'
                elif '| **Awaiting Approval** |' in line:
                    lines[i] = f'| **Awaiting Approval** | {approval} | {approval_status} |'
                elif '| **Tasks Completed Today** |' in line:
                    lines[i] = f'| **Tasks Completed Today** | {done_today} | {done_status} |'
            
            content = '\n'.join(lines)
            
            # Update Needs Action Items section
            needs_action_items = self._list_pending_items()
            if needs_action_items:
                items_list = '\n'.join(f'- {item}' for item in needs_action_items)
                content = re.sub(
                    r'### Needs Action Items\n\*[^*]*\*',
                    f'### Needs Action Items\n{items_list}',
                    content
                )
            else:
                content = re.sub(
                    r'### Needs Action Items\n.*?(?=\n###|\n##|\Z)',
                    '### Needs Action Items\n*No items currently pending*\n\n',
                    content,
                    flags=re.DOTALL
                )
            
            # Update timestamp
            content = re.sub(
                r'last_updated:.*',
                f'last_updated: {datetime.now().isoformat()}',
                content
            )
            content = re.sub(
                r'\*Last generated:.*',
                f'*Last generated: {datetime.now().isoformat()} | AI Employee v0.1 (Bronze Tier)*',
                content
            )
            
            # Write updated dashboard
            self.dashboard.write_text(content, encoding='utf-8')
            self.logger.debug('Dashboard updated')
            
        except Exception as e:
            self.logger.error(f'Error updating dashboard: {e}', exc_info=True)
    
    def _list_pending_items(self) -> List[str]:
        """List pending items from Needs_Action folder."""
        items = []
        for f in self.needs_action.glob('*.md'):
            try:
                content = f.read_text(encoding='utf-8')
                # Extract subject or filename
                match = re.search(r'subject:\s*(.+)', content)
                if match:
                    items.append(f"- Email: {match.group(1).strip()}")
                else:
                    items.append(f"- File: {f.stem}")
            except:
                items.append(f"- File: {f.stem}")
        return items[:5]  # Limit to 5 items
    
    def trigger_qwen(self, prompt: str = None) -> bool:
        """
        Trigger Qwen Code to process pending items.

        Args:
            prompt: Custom prompt for Qwen (optional)

        Returns:
            True if Qwen was triggered successfully
        """
        if not prompt:
            prompt = """
You are the AI Employee. Process all items in the /Needs_Action folder.

For each item:
1. Read and understand what action is needed
2. Check the Company_Handbook.md for rules
3. Create a plan in /Plans/ if multi-step action required
4. Execute actions or create approval requests in /Pending_Approval/
5. Move processed items to /Done/

Remember:
- Always log actions taken
- Request approval for sensitive actions (payments, new contacts)
- Update the Dashboard after processing
"""

        try:
            # Check if Qwen Code is available (use shell=True on Windows)
            result = subprocess.run(
                'qwen --version',
                capture_output=True,
                text=True,
                timeout=10,
                shell=True
            )

            if result.returncode != 0:
                self.logger.warning('Qwen Code not available or not responding')
                return False

            # Log the action
            self._log_action('qwen_trigger', 'info', {'prompt_length': len(prompt)})

            self.logger.info('Qwen Code triggered')
            print(f"\n[AI] Qwen Code should process the /Needs_Action folder")
            print(f"   Prompt: {prompt[:100]}...")
            print(f"\n   Run manually: qwen --prompt \"<prompt>\"")

            return True

        except Exception as e:
            self.logger.error(f'Error triggering Qwen: {e}', exc_info=True)
            print("\n[WARNING] Error triggering Qwen Code")
            return False
    
    def _log_action(self, action_type: str, level: str, details: Dict):
        """Log an action to the logs folder."""
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'action_type': action_type,
            'level': level,
            'details': details,
        }
        
        # Append to daily log
        log_file = self.logs / f'{datetime.now().strftime("%Y-%m-%d")}.jsonl'
        
        try:
            with open(log_file, 'a', encoding='utf-8') as f:
                import json
                f.write(json.dumps(log_entry) + '\n')
        except Exception as e:
            self.logger.error(f'Error writing log: {e}')
    
    def check_approved_actions(self) -> List[Path]:
        """
        Check for approved actions ready to execute.
        
        Returns:
            List of approved action files
        """
        try:
            return list(self.approved.glob('*.md'))
        except Exception as e:
            self.logger.error(f'Error checking approved actions: {e}')
            return []
    
    def run(self):
        """
        Main run loop for the orchestrator.
        
        Continuously monitors folders and updates dashboard.
        """
        self.logger.info('Starting Orchestrator')
        self.logger.info(f'Check interval: {self.check_interval} seconds')
        
        print(f"\n[ORCH] AI Employee Orchestrator Started")
        print(f"   Vault: {self.vault_path}")
        print(f"   Auto-process: {self.auto_process}")
        print(f"\n   Monitoring folders...")
        print(f"   Press Ctrl+C to stop\n")
        
        try:
            while True:
                # Update dashboard
                self.update_dashboard()
                
                # Check for pending items
                counts = self.count_pending_items()
                
                if counts['needs_action'] > 0:
                    self.logger.info(f"{counts['needs_action']} item(s) in Needs_Action")

                    if self.auto_process:
                        self.trigger_qwen()
                    else:
                        print(f"\n[PENDING] {counts['needs_action']} item(s) pending in /Needs_Action")
                        print(f"   Run: qwen --prompt \"Process /Needs_Action folder\"")
                
                # Check for approved actions
                approved = self.check_approved_actions()
                if approved:
                    self.logger.info(f"{len(approved)} approved action(s) ready")
                    print(f"\n[APPROVED] {len(approved)} approved action(s) ready for execution")
                
                time.sleep(self.check_interval)
                
        except KeyboardInterrupt:
            self.logger.info('Orchestrator stopped by user')
        except Exception as e:
            self.logger.error(f'Fatal error: {e}', exc_info=True)
            raise


def main():
    """Main entry point."""
    # Parse arguments
    if len(sys.argv) >= 2:
        vault_path = sys.argv[1]
    else:
        vault_path = str(Path(__file__).parent.parent / 'vault')
    
    auto_process = '--auto' in sys.argv
    
    # Verify vault exists
    if not Path(vault_path).exists():
        print(f'Error: Vault path does not exist: {vault_path}')
        print('Usage: python orchestrator.py /path/to/vault [--auto]')
        sys.exit(1)
    
    # Create and run orchestrator
    orchestrator = Orchestrator(vault_path, auto_process=auto_process)
    orchestrator.run()


if __name__ == '__main__':
    main()
