"""Publish only completed files. Never overwrite an existing user file."""
from pathlib import Path
import os
import re


def clean_title(title):
    title = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', '_', title).strip(' .')
    title = title.encode('utf-8')[:150].decode('utf-8', 'ignore').rstrip(' .') or 'media'
    if re.match(r'^(con|prn|aux|nul|com[0-9]|lpt[0-9])(\.|$)', title, re.I):
        title = '_' + title
    return title


def publish(staged, destination, overwrite=False):
    """Move a finished file into place. A new name is chosen unless overwrite is set."""
    destination = Path(destination)
    if overwrite:
        os.replace(staged, destination)
        return str(destination)
    for n in range(10000):
        candidate = destination if not n else destination.with_name(
            f'{destination.stem}_{n}{destination.suffix}')
        try:
            with candidate.open('xb'):
                pass
        except FileExistsError:
            continue
        try:
            os.replace(staged, candidate)
        except BaseException:
            candidate.unlink(missing_ok=True)
            raise
        return str(candidate)
    raise FileExistsError('Too many files with this name. Choose another name.')
