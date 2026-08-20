import json
import os
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class ProxyLoader:
    @staticmethod
    def load_from_json_file(file_path):
        """Load proxies from JSON file"""
        proxies = []
        file_path = Path(file_path)

        if not file_path.exists():
            logger.error(f"Proxy file not found: {file_path}")
            return proxies

        try:
            with open(file_path, "r") as f:
                data = json.load(f)

            # Handle different JSON formats
            if isinstance(data, list):
                # Direct list of proxies
                proxies = [str(p) for p in data if p]
            elif isinstance(data, dict):
                # Try common keys
                for key in ["proxies", "proxy_list", "servers", "items"]:
                    if key in data and isinstance(data[key], list):
                        proxies = [str(p) for p in data[key] if p]
                        break
                else:
                    # If no common key, try all values
                    for key, value in data.items():
                        if isinstance(value, list) and len(value) > 0:
                            proxies = [str(p) for p in value if p]
                            break

            logger.info(f"Loaded {len(proxies)} proxies from {file_path}")

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in {file_path}: {e}")
        except Exception as e:
            logger.error(f"Error loading proxies: {e}")

        return proxies

    @staticmethod
    def load_from_file(file_path):
        """Load proxies from generic file (auto-detect format)"""
        file_path = Path(file_path)

        if not file_path.exists():
            return []

        # Check file extension
        if file_path.suffix.lower() == ".json":
            return ProxyLoader.load_from_json_file(file_path)

        # For txt files, load line by line
        try:
            with open(file_path, "r") as f:
                content = f.read()
                proxies = []
                for line in content.split("\n"):
                    line = line.strip()
                    if line and not line.startswith("#"):
                        proxies.append(line)
            return proxies
        except Exception as e:
            logger.error(f"Error loading file: {e}")
            return []
