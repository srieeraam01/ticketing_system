"""
Patch for CrewAI to fix Python 3.9 compatibility issues
"""
import sys
import os
import importlib.util
import threading
from typing import Union, Optional

def apply_patches():
    """
    Apply patches to make CrewAI compatible with Python 3.9
    """
    # Only apply patches for Python 3.9
    if sys.version_info.major == 3 and sys.version_info.minor == 9:
        # Path to the rpm_controller.py file in the site-packages
        site_packages_path = None
        for path in sys.path:
            if 'site-packages' in path:
                rpm_controller_path = os.path.join(path, 'crewai', 'utilities', 'rpm_controller.py')
                if os.path.exists(rpm_controller_path):
                    site_packages_path = rpm_controller_path
                    break
        
        if site_packages_path:
            # Read the file
            with open(site_packages_path, 'r') as file:
                content = file.read()
            
            # Replace the problematic line
            if '_timer: threading.Timer | None = PrivateAttr(default=None)' in content:
                content = content.replace(
                    '_timer: threading.Timer | None = PrivateAttr(default=None)',
                    '_timer: Optional[threading.Timer] = PrivateAttr(default=None)'
                )
                
                # Also add the import for Optional if it's missing
                if 'from typing import Optional' not in content and 'import typing' not in content:
                    content = content.replace(
                        'import threading',
                        'import threading\nfrom typing import Optional'
                    )
                
                # Write the modified content back
                with open(site_packages_path, 'w') as file:
                    file.write(content)
                
                print(f"Successfully patched CrewAI for Python 3.9 compatibility")
                return True
            else:
                print("Could not find the line to patch in rpm_controller.py")
        else:
            print("Could not find rpm_controller.py in site-packages")
    
    return False