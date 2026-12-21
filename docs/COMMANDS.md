# MOXYSHELL Command Reference

Built-in commands: 58

All examples are intended for MOXYSHELL unless stated otherwise.

## Command Index

- [`alias`](#alias)
- [`append`](#append)
- [`basename`](#basename)
- [`calc`](#calc)
- [`cat`](#cat)
- [`cd`](#cd)
- [`clear`](#clear)
- [`clear-history`](#clear-history)
- [`cp`](#cp)
- [`cut`](#cut)
- [`date`](#date)
- [`dirname`](#dirname)
- [`download`](#download)
- [`download-history`](#download-history)
- [`download-info`](#download-info)
- [`downloads`](#downloads)
- [`du`](#du)
- [`echo`](#echo)
- [`env`](#env)
- [`exit`](#exit)
- [`find`](#find)
- [`grep`](#grep)
- [`head`](#head)
- [`help`](#help)
- [`history`](#history)
- [`load`](#load)
- [`ls`](#ls)
- [`mkdir`](#mkdir)
- [`moxyai`](#moxyai)
- [`moxyai-history`](#moxyai-history)
- [`moxyai-info`](#moxyai-info)
- [`moxyai-mode`](#moxyai-mode)
- [`moxyai-reset`](#moxyai-reset)
- [`mozkit`](#mozkit)
- [`mv`](#mv)
- [`pwd`](#pwd)
- [`rev`](#rev)
- [`rm`](#rm)
- [`rmdir`](#rmdir)
- [`save`](#save)
- [`sort`](#sort)
- [`stat`](#stat)
- [`state`](#state)
- [`tail`](#tail)
- [`tee`](#tee)
- [`theme`](#theme)
- [`time`](#time)
- [`touch`](#touch)
- [`tree`](#tree)
- [`tutorial`](#tutorial)
- [`unalias`](#unalias)
- [`uniq`](#uniq)
- [`uptime`](#uptime)
- [`version`](#version)
- [`wc`](#wc)
- [`which`](#which)
- [`whoami`](#whoami)
- [`write`](#write)

## alias

Create, list or inspect session-local command shortcuts. Aliases cannot replace built-in commands.

### Syntax

```text
alias [name] [command]
```

### Examples

```text
alias
alias ll ls
alias projects "cd /projects"
alias ll
```

## append

Append text to a virtual file without replacing its contents.

### Syntax

```text
append <file> <content>
```

### Examples

```text
append notes.txt " More text"
```

## basename

Extract the final component of a virtual path without accessing the physical filesystem.

### Syntax

```text
basename <path>
```

### Examples

```text
basename /projects/main.py
basename /projects/demo/
```

## calc

Evaluate arithmetic and advanced numerical mathematics offline. Scientific mode supports large integers, high-precision decimals, trigonometry, logarithms, statistics, factorials and combinatorics. No arbitrary Python execution is permitted.

Scientific decimal operations reject overflow, subnormal results and numerical
underflow instead of silently rounding an out-of-range nonzero value to zero.
Scientific precision ranges from 16 to 200 significant digits, with at most
2,000 decimal orders of magnitude in either direction for nonzero values.
Trigonometric functions use degree inputs and machine floating-point arithmetic,
not arbitrary-precision trigonometry; nonzero inputs that convert to zero
radians are rejected. Basic arithmetic retains ordinary floating-point rounding.

### Syntax

```text
calc [--scientific] [--precision digits] <expression>
```

### Examples

```text
calc 10 + 20
calc (25 + 75) * 4
calc 2 ** 10
calc --scientific factorial(100)
calc --scientific sin(45)
calc --scientific sqrt(987654321)
calc --scientific mean(10,20,30)
calc --precision 100 1 / 7
calc --help
```

## cat

Read the contents of a virtual file.

### Syntax

```text
cat <file>
```

### Examples

```text
cat /home/guest/welcome.txt
```

## cd

Change the virtual working directory. Without arguments, return home.

### Syntax

```text
cd [path]
```

### Examples

```text
cd /projects
cd ..
cd ~
```

## clear

Clear the visible terminal screen without deleting virtual files or command history.

### Syntax

```text
clear
```

### Examples

```text
clear
```

## clear-history

Clear command history in the current session. Explicit confirmation is required. Virtual files and assistant memory are unaffected.

### Syntax

```text
clear-history --yes
```

### Examples

```text
clear-history
clear-history --yes
```

## cp

Copy a virtual file or directory to a new explicit destination. Existing destinations are protected.

### Syntax

```text
cp [-r] <source> <destination>
```

### Examples

```text
cp notes.txt backup.txt
cp -r demo demo-copy
```

## cut

Extract delimiter-separated fields using one-based field numbers or inclusive ranges.

### Syntax

```text
cut -d <delimiter> -f <fields> [file]
```

### Examples

```text
cut -d "," -f 1 data.csv
cut -d "," -f 1,3 data.csv
cut -d "," -f 2-4 data.csv
```

## date

Display the current local date.

### Syntax

```text
date
```

### Examples

```text
date
```

## dirname

Extract the parent component of a virtual path without checking whether it exists.

### Syntax

```text
dirname <path>
```

### Examples

```text
dirname /projects/main.py
dirname welcome.txt
```

## download

Simulate an offline download between 0.1 and 500 MB. The default is 25 MB. Press Ctrl+C to cancel. No real network transfer occurs.

### Syntax

```text
download <filename> [size_mb]
```

### Examples

```text
download mozkit.zip 25
download "demo file.zip" 50
```

## download-history

Displays up to the 1,000 most recent completed or cancelled simulated
transfers in the current session. Older history entries are evicted; this
does not delete virtual download files.

### Syntax

```text
download-history
```

### Examples

```text
download-history
```

## download-info

Display simulated download engine information and limits.

### Syntax

```text
download-info
```

### Examples

```text
download-info
```

## downloads

List entries in the virtual download directory.

### Syntax

```text
downloads
```

### Examples

```text
downloads
```

## du

Display actual virtual content size in bytes, not simulated download size.

### Syntax

```text
du [path]
```

### Examples

```text
du /downloads
```

## echo

Display text in the shell.

### Syntax

```text
echo <text>
```

### Examples

```text
echo "Hello Mozilla"
```

## env

Display virtual session environment variables. Physical operating system variables are not exposed.

### Syntax

```text
env [variable]
```

### Examples

```text
env
env VERSION
env MODE
env SHELL
```

## exit

End the current MOXYSHELL session.

### Syntax

```text
exit
```

### Examples

```text
exit
```

## find

Recursively locate virtual files and directories. Supports wildcard filename matching.

### Syntax

```text
find [path] [-name pattern]
```

### Examples

```text
find /projects
find /projects -name "*.py"
find / -name "*.txt"
```

## grep

Filter lines containing literal text. Supports case-insensitive, numbered and inverted matching. Accepts a virtual file or piped input.

### Syntax

```text
grep [-i] [-n] [-v] <pattern> [file]
```

### Examples

```text
grep Mozilla notes.txt
grep -i -n mozilla notes.txt
cat notes.txt | grep Mozilla
grep Mozilla < notes.txt
```

## head

Display the first ten lines by default. Use -n to select the number of lines.

### Syntax

```text
head [-n count] [file]
```

### Examples

```text
head notes.txt
head -n 5 notes.txt
cat notes.txt | head -n 3
```

## help

List commands by category or inspect detailed usage.

### Syntax

```text
help [command]
```

### Examples

```text
help
help mkdir
help download
```

## history

Display commands entered during the current shell session.

### Syntax

```text
history
```

### Examples

```text
history
```

## load

Preview or restore the saved virtual workspace. Restoration replaces the current virtual filesystem. Use --yes to confirm.

### Syntax

```text
load [--yes]
```

### Examples

```text
load
load --yes
```

## ls

List virtual directory contents.

### Syntax

```text
ls [path]
```

### Examples

```text
ls
ls /downloads
```

## mkdir

Create a virtual directory. Use -p to create missing parents.

### Syntax

```text
mkdir [-p] <path>
```

### Examples

```text
mkdir projects
mkdir -p /projects/demo/src
```

## moxyai

Launch the offline rule-based assistant, ask questions or enter interactive conversation mode. No external AI service is used.

### Syntax

```text
moxyai [question | ask | chat | help]
```

### Examples

```text
moxyai "How do I use mkdir?"
moxyai ask "Where am I?"
moxyai chat
moxyai help
```

## moxyai-history

Display recorded assistant conversations from the current session. Conversation memory is stored locally in memory.

### Syntax

```text
moxyai-history
```

### Examples

```text
moxyai-history
moxyai memory
```

## moxyai-info

Display assistant version, simulation mode, personalities, supported intents, knowledge coverage and memory capacity.

### Syntax

```text
moxyai-info
```

### Examples

```text
moxyai-info
moxyai info
```

## moxyai-mode

View or switch assistant personalities. Available modes are MOXY, ARCHITECT, SENTINEL, EXPLORER and NOVA.

### Syntax

```text
moxyai-mode [personality]
```

### Examples

```text
moxyai-mode
moxyai-mode architect
moxyai-mode sentinel
moxyai-mode explorer
moxyai-mode nova
moxyai-mode moxy
```

## moxyai-reset

Clear assistant conversation memory and restore the default MOXY personality. Virtual files are unaffected.

### Syntax

```text
moxyai-reset
```

### Examples

```text
moxyai-reset
moxyai reset
```

## mozkit

Provision virtual workspaces using bundled TOML presets. Inspired by SLIIT Mozilla's MozKit. No physical software installation takes place.

### Syntax

```text
mozkit [list | inspect | plan | apply | info | help]
```

### Examples

```text
mozkit list
mozkit inspect developer
mozkit plan developer
mozkit apply developer
mozkit info
```

## mv

Move or rename a virtual file or directory. Existing destinations are protected.

### Syntax

```text
mv <source> <destination>
```

### Examples

```text
mv notes.txt renamed.txt
```

## pwd

Display the current virtual working directory.

### Syntax

```text
pwd
```

### Examples

```text
pwd
```

## rev

Reverse the characters in each line of a virtual text file or piped input.

### Syntax

```text
rev [file]
```

### Examples

```text
rev notes.txt
echo Mozilla | rev
rev < notes.txt
```

## rm

Remove a virtual file. Use -r for directories. Review the path first.

### Syntax

```text
rm [-r] <path>
```

### Examples

```text
rm notes.txt
rm -r /projects/demo
```

## rmdir

Remove an empty virtual directory.

### Syntax

```text
rmdir <directory>
```

### Examples

```text
rmdir empty-folder
```

## save

Save virtual files, directories, metadata, current directory, aliases and theme to a local JSON snapshot. Replaces the previous snapshot. History is not saved.

### Syntax

```text
save
```

### Examples

```text
save
```

## sort

Sort virtual text lines. Supports reverse sorting and removal of duplicate lines.

### Syntax

```text
sort [-r] [-u] [file]
```

### Examples

```text
sort names.txt
sort -r names.txt
sort -u names.txt
cat names.txt | sort
```

## stat

Display virtual file or directory metadata.

### Syntax

```text
stat <path>
```

### Examples

```text
stat notes.txt
```

## state

Inspect local workspace persistence, snapshot version, storage size and saved preferences. Persistence is manual and unencrypted.

### Syntax

```text
state
```

### Examples

```text
state
```

## tail

Display the last ten lines by default. Use -n to select the number of lines.

### Syntax

```text
tail [-n count] [file]
```

### Examples

```text
tail notes.txt
tail -n 5 notes.txt
cat notes.txt | tail -n 3
```

## tee

Write piped or redirected input into a virtual file while forwarding the original text stream. Use -a to append instead of replacing content.

### Syntax

```text
tee [-a] <file>
```

### Examples

```text
echo Mozilla | tee notes.txt
echo Firefox | tee -a notes.txt
sort names.txt | tee sorted.txt | uniq
tee copy.txt < notes.txt
```

## theme

List or select one of six terminal color themes. Theme selection applies to the current shell session.

### Syntax

```text
theme [name]
```

### Examples

```text
theme
theme ember
theme midnight
theme arctic
theme forest
theme violet
theme default
```

## time

Display the current local time.

### Syntax

```text
time
```

### Examples

```text
time
```

## touch

Create an empty virtual file or update its modification time.

### Syntax

```text
touch <file>
```

### Examples

```text
touch notes.txt
```

## tree

Display the virtual directory hierarchy.

### Syntax

```text
tree [path]
```

### Examples

```text
tree
tree /
```

## tutorial

Launch MOXY ACADEMY interactive terminal training. Complete eight practical lessons inside an isolated virtual workspace without modifying existing files.

### Syntax

```text
tutorial [start|list|help]
```

### Examples

```text
tutorial
tutorial start
tutorial list
tutorial help
```

## unalias

Remove a command alias from the current shell session.

### Syntax

```text
unalias <name>
```

### Examples

```text
unalias ll
```

## uniq

Filter consecutive duplicate lines. Use -c to count occurrences.

### Syntax

```text
uniq [-c] [file]
```

### Examples

```text
uniq names.txt
uniq -c names.txt
sort names.txt | uniq -c
```

## uptime

Display the duration of the current shell session.

### Syntax

```text
uptime
```

### Examples

```text
uptime
```

## version

Display the MOXYSHELL version.

### Syntax

```text
version
```

### Examples

```text
version
```

## wc

Count newline characters, words and UTF-8 bytes. Use -l, -w or -c to display one statistic.

### Syntax

```text
wc [-l|-w|-c] [file]
```

### Examples

```text
wc notes.txt
wc -l notes.txt
ls | wc -l
wc -l < notes.txt
```

## which

Identify a registered MOXYSHELL built-in command or display a session-local alias expansion.

### Syntax

```text
which <command>
```

### Examples

```text
which moxyai
which ls
which ll
```

## whoami

Display the current virtual username.

### Syntax

```text
whoami
```

### Examples

```text
whoami
```

## write

Write text to a virtual file, replacing existing contents.

### Syntax

```text
write <file> <content>
```

### Examples

```text
write notes.txt "Hello Mozilla"
```
