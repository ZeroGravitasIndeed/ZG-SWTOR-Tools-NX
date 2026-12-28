import os
import platform
import subprocess
from pathlib import Path

def get_documents_dir():
    """
    Retrieve the absolute path to the current user's Documents directory.

    This function supports Windows, macOS, and Linux, accounting for
    differences in how each operating system handles user directories.

    Platform-specific behavior:
        Windows:
            Uses the USERPROFILE environment variable to locate the
            user's home directory, then appends the Documents folder.
            Example: C:\\Users\\john\\Documents
            
            (Windows installations with redirected or customized
             Documents folders would require the Windows
             Known Folders API for complete accuracy, though.)

        macOS:
            Uses the user's home directory, typically located under
            /Users/<username>, then appends the Documents folder.
            Example: /Users/john/Documents

        Linux:
            Attempts to retrieve the Documents directory using the
            xdg-user-dir utility. This respects the user's XDG
            configuration, which allows Documents to be located
            somewhere other than the default $HOME/Documents path.

            If xdg-user-dir is unavailable, fails, or returns a
            directory that does not exist, the function falls back
            to $HOME/Documents.

    Returns:
        pathlib.Path:
            An absolute Path object representing the user's
            Documents directory.

    Notes:
        - The function does not create the Documents directory.
        - Linux systems may require the xdg-user-dirs package.
        - If the configured Linux Documents directory does not exist,
          the default $HOME/Documents path is returned.
        - The returned path is not guaranteed to exist.
    """


    # Identify the operating system so that the appropriate
    # platform-specific method can be used.
    system = platform.system()

    # Resolve the current user's home directory.
    # This avoids hardcoding usernames or home directory locations.
    home = Path.home()

    if system == "Linux":
        # Linux supports configurable standard user directories
        # through the XDG User Directory specification.
        #
        # Use xdg-user-dir to retrieve the configured Documents
        # directory rather than assuming it is always located at
        # $HOME/Documents.
        try:
            result = subprocess.run(
                ["xdg-user-dir", "DOCUMENTS"],
                capture_output=True,
                text=True,
                check=True,
                timeout=5
            )

            # Convert the command output into a pathlib.Path object.
            # Remove any surrounding whitespace or newline characters.
            path = Path(result.stdout.strip())

            # Only accept an absolute path that points to an existing
            # directory. Otherwise, continue to the fallback behavior.
            if path.is_absolute() and path.is_dir():
                return path

        except (FileNotFoundError, subprocess.SubprocessError):
            # FileNotFoundError:
            #   The xdg-user-dir executable is not installed or
            #   cannot be found in the system PATH.
            #
            # SubprocessError:
            #   The command failed, timed out, or returned a
            #   non-zero exit status.
            #
            # In either case, fall back to the conventional
            # Documents directory under the user's home directory.
            pass

    elif system == "Windows":
        # Windows stores user-specific files under USERPROFILE.
        # Append Documents to obtain the conventional Documents path.
        #
        # Example:
        #   USERPROFILE = C:\Users\john
        #   Result      = C:\Users\john\Documents
        return Path(os.environ["USERPROFILE"]) / "Documents"

    # macOS uses /Users/<username> as the conventional home directory.
    # Linux also conventionally uses /home/<username>.
    #
    # For both platforms, Documents is normally a subdirectory
    # of the user's home directory.
    #
    # This also serves as the fallback for Linux if the XDG lookup
    # fails or the configured directory does not exist.
    return home / "Documents"




import xml.etree.ElementTree as ET

def load_xml_file(file_path):
    """
    Open an XML file and return its contents as an ElementTree object.

    Parameters:
    file_path (str): The path to the XML file to be opened.

    Returns:
    ElementTree: The contents of the XML file as an ElementTree object.

    Raises:
    FileNotFoundError: If the specified file does not exist.
    ET.ParseError: If the file contains invalid XML.
    Exception: For any other exceptions that may occur.
    """

    try:
        # Parse the XML file
        tree = ET.parse(file_path)
        
        return tree

    except FileNotFoundError:
        # Raise an error if the file is not found
        print(f"Error: The file '{file_path}' does not exist.")
        raise

    except ET.ParseError:
        # Raise an error if the file contains invalid XML
        print(f"Error: The file '{file_path}' contains invalid XML.")
        raise

    except Exception as e:
        # Raise any other exceptions that may occur
        print(f"An unexpected error occurred: {e}")
        raise




import json

def load_json_file(file_path):
    """
    Open a JSON file and return its contents as a Python dictionary.

    Parameters:
    file_path (str): The path to the JSON file to be opened.

    Returns:
    dict: The contents of the JSON file as a dictionary.

    Raises:
    FileNotFoundError: If the specified file does not exist.
    json.JSONDecodeError: If the file contains invalid JSON.
    Exception: For any other exceptions that may occur.
    """



    try:
        # Open the file in read mode
        with open(file_path, 'r') as file:
            # Load the JSON data from the file
            data = json.load(file)
        
        return data

    except FileNotFoundError:
        # Raise an error if the file is not found
        print(f"Error: The file '{file_path}' does not exist.")
        raise

    except json.JSONDecodeError:
        # Raise an error if the file contains invalid JSON
        print(f"Error: The file '{file_path}' contains invalid JSON.")
        raise

    except Exception as e:
        # Raise any other exceptions that may occur
        print(f"An unexpected error occurred: {e}")
        raise




import os
import tarfile

def extract_tar_zst(archive_path: str, dest_dir: str) -> None:
    """
    Extract a .tar.zst archive into a directory, preserving its hierarchy.

    The archive is assumed to be trusted: no path or link validation is done.

    :param archive_path: Path to the .tar.zst file.
    :param dest_dir: Directory to extract into; created if missing.
    
    :raises FileNotFoundError: If ``archive_path`` does not exist.
    :raises zstandard.ZstdError: If the zstd stream is corrupt.
    :raises tarfile.TarError: If the tar payload is malformed.
    """
    

    import zstandard  # so far bundled with Blender's Python

    # Create the destination (and parents) if it does not exist yet.
    os.makedirs(dest_dir, exist_ok=True)

    with open(archive_path, "rb") as raw:
        dctx = zstandard.ZstdDecompressor()

        # read_across_frames=True reads concatenated zstd frames as a single
        # stream, so multi-frame archives are not silently truncated.
        with dctx.stream_reader(raw, read_across_frames=True) as stream:

            # "r|" = forward-only stream mode, required because the
            # decompressed stream is not seekable. Memory use stays bounded.
            with tarfile.open(fileobj=stream, mode="r|") as tar:

                # "fully_trusted" keeps tar contents unmodified and avoids
                # the default-filter deprecation warning on newer Pythons.
                # Binary and JSON files are written byte-for-byte either way.
                tar.extractall(dest_dir, filter="fully_trusted")




import pickle
from pathlib import Path
from typing import Any

def save_pickle_file(data: Any, filepath: str | Path, protocol: str | int = "DEFAULT_PROTOCOL") -> bool:
    """Save data to a file using pickle. Returns True on success, False on error."""
    

    path = Path(filepath)
    
    if isinstance(protocol, int) and protocol > 0 and protocol <= pickle.HIGHEST_PROTOCOL:
        protocol_number = protocol
    elif isinstance(protocol, str):
        if protocol == "DEFAULT_PROTOCOL":
            protocol_number = pickle.DEFAULT_PROTOCOL
        elif protocol == "HIGHEST_PROTOCOL":
            protocol_number = pickle.HIGHEST_PROTOCOL
    
    try:
        # Create parent directories if they don't exist
        if path.parent and not path.parent.exists():
            path.parent.mkdir(parents=True, exist_ok=True)

        with path.open('wb') as file:
            pickle.dump(data, file, protocol=protocol_number)
        return True

    except TypeError as e:
        print(f"Error: Data is not picklable - {e}")
        return False
    except pickle.PickleError as e:
        print(f"Error: Pickling failed - {e}")
        return False
    except (OSError, IOError) as e:
        print(f"Error: Could not write to file '{path}' - {e}")
        return False
    except Exception as e:
        print(f"Unexpected error while saving pickle: {e}")
        return False




import pickle
from pathlib import Path
from typing import Any

def load_pickle_file(filepath: str | Path, default: Any = None) -> Any:
    """Load data from a pickle file. Returns the data on success, or `default` on error."""


    path = Path(filepath)
    try:
        with path.open('rb') as file:
            return pickle.load(file)

    except FileNotFoundError:
        print(f"Error: File not found - '{path}'")
        return default
    except PermissionError as e:
        print(f"Error: Permission denied reading '{path}' - {e}")
        return default
    except EOFError:
        print(f"Error: File is empty or truncated - '{path}'")
        return default
    except pickle.UnpicklingError as e:
        print(f"Error: Failed to unpickle file '{path}' - {e}")
        return default
    except pickle.PickleError as e:
        print(f"Error: Unpickling failed - {e}")
        return default
    except (OSError, IOError) as e:
        print(f"Error: Could not read file '{path}' - {e}")
        return default
    except Exception as e:
        print(f"Unexpected error while loading pickle: {e}")
        return default

