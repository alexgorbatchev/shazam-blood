blood := env_var_or_default("BLOOD", "blood")

default:
    @just --list

setup:
    {{ blood }} --frozen pkg fetch

check:
    {{ blood }} --frozen check
    {{ blood }} --frozen lint
    just test

test *args:
    time {{ blood }} --frozen test {{ args }}

test-affected base:
    #!/usr/bin/env bash
    set -euo pipefail
    if git diff --quiet {{ quote(base) }} -- . ':(exclude)README.md' ':(exclude)LICENSE' ':(exclude).gitignore'; then
        echo 'No executable test inputs changed.'
    else
        echo 'Running the Shazam library suite because a package or fixture input changed.'
        just test
    fi
