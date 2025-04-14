import sys
import os
import hashlib
import zlib
import argparse
import stat

# --- Command Handler Functions ---
# Define dedicated handler functions for each Git command.
# These functions will be called by the main parser based on the command given.

def handle_init(args):
    """Handles the 'init' command."""

    # Always initialize in the current directory
    repo_path = "."
    git_dir = os.path.join(repo_path, ".git") # Path to the .git directory

    # Create base directories, handling potential path differences
    try:
        os.makedirs(os.path.join(git_dir, "objects"), exist_ok=True)
        os.makedirs(os.path.join(git_dir, "refs", "heads"), exist_ok=True) # Create refs/heads
        os.makedirs(os.path.join(git_dir, "refs", "tags"), exist_ok=True) # Create refs/tags

        # Create the HEAD file
        with open(os.path.join(git_dir, "HEAD"), "w") as f:
            f.write("ref: refs/heads/main\n")

        print(f"Initialized empty Git repository in {os.path.abspath(git_dir)}/")

    except OSError as e:
        print(f"Error creating repository structure: {e}", file=sys.stderr)
        sys.exit(1)


def handle_cat_file(args):
    """Handles the 'cat-file' command."""

    object_sha = args.object # Get the object SHA from parsed args
    object_path = os.path.join(".git", "objects", object_sha[:2], object_sha[2:])

    if not os.path.exists(object_path):
        print(f"fatal: Not a valid object name {object_sha}", file=sys.stderr)
        sys.exit(1)

    try:
        with open(object_path, "rb") as f:
            raw = zlib.decompress(f.read())
            # Find the null byte separating header and content
            null_byte_index = raw.find(b'\0')
            if null_byte_index == -1:
                print(f"fatal: Invalid object format for {object_sha}", file=sys.stderr)
                sys.exit(1)

            header = raw[:null_byte_index]
            content = raw[null_byte_index + 1:]

            # Decode header to check type (e.g., "blob 12\0")
            header_str = header.decode()
            obj_type, obj_size_str = header_str.split(' ')
            obj_size = int(obj_size_str)

            # Check if content size matches header size
            if len(content) != obj_size:
                print(f"fatal: Object {object_sha} has inconsistent size (expected {obj_size}, got {len(content)})", file=sys.stderr)
                sys.exit(1)

            # Perform action based on the flag provided
            if args.p: # Pretty-print content
                print(content.decode('utf-8'), end="")
            elif args.t: # Print object type
                print(obj_type)
            elif args.s: # Print object size
                print(obj_size)

    except FileNotFoundError:
        print(f"fatal: Not a valid object name {object_sha}", file=sys.stderr)
        sys.exit(1)
    except zlib.error:
        print(f"fatal: Error decompressing object {object_sha}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"An unexpected error occurred: {e}", file=sys.stderr)
        sys.exit(1)


def handle_hash_object(args):
    """Handles the 'hash-object' command."""

    file_path = args.file
    write_object = args.w # Check if -w flag is present

    try:
        with open(file_path, "rb") as f:
            content = f.read()

        # Write the blob content and calculate SHA-1 hash using helper function
        sha1 = hash_and_write_object("blob", content, write_object)

        # Always print the SHA-1 hash
        print(sha1)

    except FileNotFoundError:
        print(f"fatal: Cannot open '{file_path}': No such file or directory", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"An error occurred: {e}", file=sys.stderr)
        sys.exit(1)

def hash_and_write_object(obj_type, content, write_object=False):
    """
    Constructs, hashes, and optionally writes a Git object (blob, tree, etc.).

    Args:
        obj_type (str): The type of the object ("blob", "tree", "commit", "tag").
        content (bytes): The raw content of the object.
        write_object (bool): If True, write the object to the .git/objects database.

    Returns:
        str: The hexadecimal SHA-1 hash of the object.

    Raises:
        Exception: For potential errors during hashing or compression.
    """

    try:
        # Construct the header: "<type> <size>\0<content>"
        header = f"{obj_type} {len(content)}\0".encode()
        store = header + content

        # Calculate SHA-1 hash
        sha1 = hashlib.sha1(store).hexdigest()

        # Optionally write the object to the database
        if write_object:
            object_dir = os.path.join(".git", "objects", sha1[:2])
            object_path = os.path.join(object_dir, sha1[2:])

            # Create the subdirectory if it doesn't exist
            if not os.path.exists(object_dir):
                 os.makedirs(object_dir, exist_ok=True)

            # Write the compressed content, avoid overwriting
            if not os.path.exists(object_path):
                with open(object_path, "wb") as f_out:
                    f_out.write(zlib.compress(store))

        # Always return the calculated hash
        return sha1

    except Exception as e:
        print(f"Error in hash_and_write_object (type: {obj_type}, size: {len(content)}): {e}", file=sys.stderr)
        sys.exit(1)


def handle_ls_tree(args):
    """Handles the 'ls-tree' command."""

    tree_sha = args.tree_sha
    name_only = args.name_only

    object_path = os.path.join(".git", "objects", tree_sha[:2], tree_sha[2:])

    if not os.path.exists(object_path):
        print(f"fatal: Not a valid object name {tree_sha}", file=sys.stderr)
        sys.exit(1)

    try:
        with open(object_path, "rb") as f:
            raw_compressed = f.read()
            if not raw_compressed:
                 print(f"fatal: Tree object {tree_sha} is empty", file=sys.stderr)
                 sys.exit(1)
            raw = zlib.decompress(raw_compressed)

        # Verify Header
        null_byte_index = raw.find(b'\0')
        if null_byte_index == -1:
            print(f"fatal: Invalid tree object format for {tree_sha} (missing null byte)", file=sys.stderr)
            sys.exit(1)

        header = raw[:null_byte_index]
        content = raw[null_byte_index + 1:]

        try:
            header_str = header.decode()
            obj_type, obj_size_str = header_str.split(' ')
            obj_size = int(obj_size_str)
        except (UnicodeDecodeError, ValueError) as e:
             print(f"fatal: Invalid object header for {tree_sha}: {e}", file=sys.stderr)
             sys.exit(1)

        if obj_type != "tree":
            print(f"fatal: object {tree_sha} is not a tree", file=sys.stderr)
            sys.exit(1)

        if len(content) != obj_size:
            print(f"fatal: Tree object {tree_sha} has inconsistent size (expected {obj_size}, got {len(content)})", file=sys.stderr)
            sys.exit(1)

        # Parse Tree Content
        # Format: <mode> <name>\0<20_byte_sha><mode> <name>\0<20_byte_sha>...
        pos = 0
        while pos < len(content):
            # Find the space after the mode
            space_index = content.find(b' ', pos)
            if space_index == -1:
                print(f"fatal: Invalid tree entry format in {tree_sha} (missing space)", file=sys.stderr)
                sys.exit(1)
            mode_str = content[pos:space_index].decode('utf-8')

            # Find the null byte after the name
            null_index = content.find(b'\0', space_index + 1)
            if null_index == -1:
                print(f"fatal: Invalid tree entry format in {tree_sha} (missing null terminator for name)", file=sys.stderr)
                sys.exit(1)
            name_bytes = content[space_index + 1:null_index]
            name = name_bytes.decode('utf-8')

            # Extract the 20-byte SHA1 hash
            sha_start = null_index + 1
            sha_end = sha_start + 20
            if sha_end > len(content):
                 print(f"fatal: Invalid tree entry format in {tree_sha} (incomplete SHA)", file=sys.stderr)
                 sys.exit(1)
            sha_bytes = content[sha_start:sha_end]
            entry_sha_hex = sha_bytes.hex()

            # Output
            if name_only:
                print(name)
            else:
                # Determine type from mode based on exact valid values and format mode for output
                if mode_str == '40000': # Directories
                    entry_type = "tree"
                    output_mode = "040000" # git prints tree mode with leading zero
                elif mode_str == '100644': # Regular file
                    entry_type = "blob"
                    output_mode = mode_str
                elif mode_str == '100755': # Executable file
                    entry_type = "blob"
                    output_mode = mode_str
                elif mode_str == '120000': # Symbolic link
                    entry_type = "blob" # Represented as a blob containing the link path
                    output_mode = mode_str

                # Format: <mode> <type> <sha>\t<name>
                print(f"{output_mode} {entry_type} {entry_sha_hex}\t{name}")

            # Move position to the start of the next entry
            pos = sha_end

    except FileNotFoundError: # Should have been caught earlier, but good practice
        print(f"fatal: Not a valid object name {tree_sha}", file=sys.stderr)
        sys.exit(1)
    except zlib.error:
        print(f"fatal: Error decompressing object {tree_sha}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"An unexpected error occurred while processing tree {tree_sha}: {e}", file=sys.stderr)
        sys.exit(1)


def handle_write_tree(args):
    """Handles the 'write-tree' command."""

    # Call the recursive function starting at the current directory '.'
    # The recursive function handles writing objects and returns the top-level tree SHA
    try:
        tree_sha = write_tree_recursive(".")
        print(tree_sha) # Print the final SHA hash to stdout
    except Exception as e:
        print(f"Error during write-tree: {e}", file=sys.stderr)
        sys.exit(1)

# Recursive function to build and write tree objects
def write_tree_recursive(directory="."):
    """
    Recursively generates tree objects for a directory and its contents.
    Returns the hexadecimal SHA-1 hash of the tree object for this directory.
    """

    entries_data = [] # To store tuples of (mode, name, sha1_bytes)

    # List directory contents, handle potential errors like permission denied
    try:
        dir_contents = sorted(os.listdir(directory)) # Sort names alphabetically
    except OSError as e:
        print(f"Error listing directory '{directory}': {e}", file=sys.stderr)
        sys.exit(1)

    for name in dir_contents:
        path = os.path.join(directory, name)

        # Ignore the .git directory
        if name == ".git":
            continue

        # Determine file mode (using stat)
        try:
            file_stat = os.stat(path)
            if stat.S_ISDIR(file_stat.st_mode):
                mode = b'40000' # Directory mode
                # Recursively write the tree for the subdirectory
                subtree_sha_hex = write_tree_recursive(path)
                sha1_bytes = bytes.fromhex(subtree_sha_hex)
            elif stat.S_ISREG(file_stat.st_mode):
                 # Check for executable bit (owner, group, or other)
                is_executable = (file_stat.st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH))
                mode = b'100755' if is_executable else b'100644' # File mode
                # Read file content and write blob object
                try:
                    with open(path, "rb") as f:
                        file_content = f.read()
                except IOError as e:
                    print(f"Error reading file '{path}': {e}", file=sys.stderr)
                    sys.exit(1)
                # Create and write blob object (header + content)
                blob_sha_hex = hash_and_write_object("blob", file_content, write_object=True)
                sha1_bytes = bytes.fromhex(blob_sha_hex)

        except OSError as e:
            print(f"Error accessing path '{path}': {e}", file=sys.stderr)
            # Decide whether to exit or just skip this entry
            continue # Let's skip problematic entries

        # Add entry details (mode, name, binary SHA)
        entries_data.append((mode, name.encode('utf-8'), sha1_bytes))

    # Construct the tree content
    # Entries must be sorted by name, which we did when listing the directory
    tree_content = b""
    for mode, name, sha1_bytes in entries_data:
        # Format: <mode> <name>\0<20_byte_sha>
        tree_content += mode + b' ' + name + b'\0' + sha1_bytes

    # Write the tree object itself
    tree_sha_hex = hash_and_write_object("tree", tree_content, write_object=True)

    return tree_sha_hex


def handle_commit_tree(args):
    """Handles the 'commit-tree' command."""

    # Extract arguments from the CLI parser
    tree_sha = args.tree_sha         # SHA-1 hash of the tree object this commit points to
    parent = args.parent             # SHA-1 hash of the parent commit (if any)
    message = args.message           # Commit message

    # Build the commit object's content following Git's commit object format
    # https://git-scm.com/docs/git-commit-tree for reference
    content = b"".join([
        b"tree %b\n" % tree_sha.encode(),   # Tree entry (points to the root tree of the commit)
        b"parent %b\n" % parent.encode(),   # Parent entry (for non-initial commits)
        b"author Hitanshu Dhawan <hitanshudhawan1996@gmail.com> 1744637276 +0530\n",  # Author metadata
        b"committer Hitanshu Dhawan <hitanshudhawan1996@gmail.com> 1744637276 +0530\n\n",  # Committer metadata
        message.encode(),                   # The actual commit message
        b"\n",                              # Newline to terminate the message section
    ])

    # Write the commit object to the object store and compute its SHA-1 hash
    sha1 = hash_and_write_object("commit", content, write_object=True)

    # Print the resulting commit object's SHA-1 hash
    print(sha1)


def handle_clone(args):
    """Handles the 'clone' command (placeholder)."""
    print(f"--- Placeholder for clone ---")
    print(f"Repository URL: {args.repository}")
    # Determine target directory
    if args.directory:
        target_dir = args.directory
    else:
        # Basic logic to get default directory name from URL
        target_dir = args.repository.split('/')[-1]
        if target_dir.endswith('.git'):
            target_dir = target_dir[:-4]
    print(f"Target Directory: {target_dir}")
    # TODO: Implement actual clone logic here
    # 1. Create the target directory
    # 2. Initialize a git repository inside it (`handle_init`)
    # 3. Set up remote 'origin' pointing to args.repository in the new repo's config
    # 4. Implement network protocol (e.g., smart HTTP or dummy) to fetch objects and refs
    # 5. Check out the default branch (e.g., main/master) into the working directory
    pass


def main():

    # Create the top-level parser
    parser = argparse.ArgumentParser(
        prog="codecrafters-git", # Program name to show in help
        description="A simplified Git clone implemented in Python.",
        # Allow showing help even if no subcommand is given correctly
        add_help=True
    )

    # Create subparsers for commands (like 'git init', 'git add', etc.)
    # 'dest="command"' stores the name of the subcommand used in 'args.command'
    # 'required=True' ensures that a command must be provided
    subparsers = parser.add_subparsers(dest="command", required=True, title="Commands", metavar="<command>")

    # --- Define Parser for 'init' command ---
    init_parser = subparsers.add_parser(
        "init",
        help="Create an empty Git repository or reinitialize an existing one.",
        description="Initializes a new Git repository in the current directory."
    )
    # Link this subparser to the handler function
    init_parser.set_defaults(func=handle_init)

    # --- Define Parser for 'cat-file' command ---
    cat_file_parser = subparsers.add_parser(
        "cat-file",
        help="Provide content, type or size information for repository objects.",
        description="Displays information about a Git object (blob, tree, commit, tag)."
    )
    # Mutually exclusive group for options like -p, -t, -s (only one can be used)
    type_group = cat_file_parser.add_mutually_exclusive_group(required=True)
    type_group.add_argument(
        "-p",
        action="store_true", # Stores True if flag is present, False otherwise
        help="Pretty-print the object's content."
    )
    type_group.add_argument(
        "-t",
        action="store_true",
        help="Show the object's type (blob, tree, commit, tag)."
    )
    type_group.add_argument(
        "-s",
        action="store_true",
        help="Show the object's size in bytes."
    )
    cat_file_parser.add_argument(
        "object", # Positional argument for the object SHA
        help="The SHA-1 hash (or other valid reference) of the object."
    )
    # Link this subparser to the handler function
    cat_file_parser.set_defaults(func=handle_cat_file)

    # --- Define Parser for 'hash-object' command ---
    hash_object_parser = subparsers.add_parser(
        "hash-object",
        help="Compute object ID and optionally create a blob from a file.",
        description="Calculates the SHA-1 hash of a file as a Git blob object. With -w, writes the object to the database."
    )
    hash_object_parser.add_argument(
        "-w",
        action="store_true",
        help="Actually write the object into the object database."
    )
    hash_object_parser.add_argument(
        "file",
        help="Path to the file to hash."
    )
    # Link this subparser to the handler function
    hash_object_parser.set_defaults(func=handle_hash_object)

    # --- Define Parser for 'ls-tree' command ---
    ls_tree_parser = subparsers.add_parser(
        "ls-tree",
        help="List the contents of a tree object.",
        description="Shows the files and subdirectories contained within a given tree object."
    )
    ls_tree_parser.add_argument(
        "--name-only",
        action="store_true",
        help="List only filenames (instead of mode, type, SHA, and filename)."
    )
    ls_tree_parser.add_argument(
        "tree_sha",
        help="The SHA-1 hash (or reference) of the tree object."
    )
    # Link this subparser to the handler function
    ls_tree_parser.set_defaults(func=handle_ls_tree)

    # --- Define Parser for 'write-tree' command ---
    write_tree_parser = subparsers.add_parser(
        "write-tree",
        help="Create a tree object from the current directory.",
        description="Reads the current directory and writes a new tree object."
    )
    # Link this subparser to the handler function
    write_tree_parser.set_defaults(func=handle_write_tree)

    # --- Define Parser for 'commit-tree' command ---
    commit_tree_parser = subparsers.add_parser(
        "commit-tree",
        help="Create a new commit object.",
        description="Creates a commit object from a given tree SHA, parent commits, and a commit message."
    )
    commit_tree_parser.add_argument(
        "tree_sha",
        help="The SHA-1 hash of the tree object for this commit."
    )
    commit_tree_parser.add_argument(
        "-p",
        "--parent",
        metavar="<commit_sha>",
        help="Specify a parent commit SHA-1 ID. Use multiple -p for merge commits."
    )
    commit_tree_parser.add_argument(
        "-m",
        "--message",
        required=True,
        metavar="<message>",
        help="The commit log message."
    )
    # Link this subparser to the handler function
    commit_tree_parser.set_defaults(func=handle_commit_tree)

    # --- Define Parser for 'clone' command ---
    clone_parser = subparsers.add_parser(
        "clone",
        help="Clone a repository into a new directory.",
        description="Fetches a remote repository and creates a local copy."
    )
    clone_parser.add_argument(
        "repository",
        help="The URL of the repository to clone (e.g., https://...)."
    )
    clone_parser.add_argument(
        "directory",
        nargs="?", # Optional directory name
        help="The name of the new directory to clone into. Defaults based on repository name."
    )
    # Link this subparser to the handler function
    clone_parser.set_defaults(func=handle_clone)


    # --- Parse the arguments ---
    # `parse_args()` will look at `sys.argv`, determine which command was run,
    # and parse the specific arguments for that command.
    try:
        args = parser.parse_args()
        # Call the function associated with the chosen command (set by set_defaults)
        args.func(args)
    except AttributeError:
        # This can happen if no command was provided and required=True wasn't set on subparsers,
        # or if somehow func wasn't set. argparse usually handles 'no command' error.
        parser.print_help()
    except Exception as e:
        print(f"Error parsing arguments: {e}", file=sys.stderr)
        parser.print_usage() # Show usage information on error
        sys.exit(1)


if __name__ == "__main__":
    main()
