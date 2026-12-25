#!/bin/sh
# Builds the shared library next to the Python package. BLOOD names the compiler.
cd "$(dirname "$0")/blood" && "${BLOOD:-blood}" build mistune --emit cdylib -o ../mistune_blood/_core.dylib "$@"
