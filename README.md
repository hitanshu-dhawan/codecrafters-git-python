# Build Your Own Git (Python)

This project is a custom implementation of the Git version control system, created as part of the CodeCrafters "Build Your Own Git" challenge. It's written in Python and aims to replicate some of the core functionalities of Git from scratch.

## Description

This program provides a simplified version of Git, capable of initializing a repository, managing objects (blobs, trees, commits), and inspecting the repository's state. It is a command-line tool that mimics the behavior of native Git commands.

## Features

The following Git commands have been implemented:

-   `init`: Creates an empty Git repository in the current directory. This includes the `.git` directory structure with `objects`, `refs`, and the `HEAD` file.
-   `cat-file`: Provides content, type, or size information for repository objects.
-   `hash-object`: Computes an object's SHA-1 hash and can optionally write it to the object database.
-   `ls-tree`: Lists the contents of a tree object, showing file modes, types, SHAs, and names.
-   `write-tree`: Creates a tree object from the current state of the working directory.
-   `commit-tree`: Creates a new commit object from a given tree and parent commit.
-   `clone`: A placeholder for the clone functionality.

## How to Run

### Prerequisites

-   Python 3.x

### Execution

The program is executed through the `your_program.sh` script. The first argument to the script is the Git command, followed by any arguments for that command.

```bash
./your_program.sh <command> [args...]
```

### Examples

**Initialize a new repository:**

```bash
./your_program.sh init
```

**Create a blob object from a file:**

```bash
echo "hello world" > file.txt
./your_program.sh hash-object -w file.txt
# This will output the SHA-1 hash of the new blob object
```

**Inspect an object's content:**

```bash
# Replace <object_sha> with the hash from the previous command
./your_program.sh cat-file -p <object_sha>
```

**List the contents of a tree:**
```bash
# First, create a tree
TREE_SHA=$(./your_program.sh write-tree)

# Then, list its contents
./your_program.sh ls-tree --name-only $TREE_SHA
```

## Project Structure

-   `app/main.py`: The main Python script containing the logic for all implemented Git commands.
-   `your_program.sh`: The entry point script used to execute the program.
-   `.git/`: The directory where Git repository data is stored (created by the `init` command).
