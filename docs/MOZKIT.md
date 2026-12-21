# MozKit Integration

MOXYSHELL includes an independently implemented workspace
provisioning system inspired by MozKit.

## Original Project

- Project: MozKit
- Developer: Mozilla Campus Club of SLIIT
- Repository:
  https://github.com/Mozilla-Campus-Club-of-SLIIT/mozkit
- Original project license: MPL-2.0

## Our Implementation

MOXYSHELL explores MozKit's declarative configuration
concept using Python and TOML-based workspace presets.

The implementation is designed for educational purposes
and the SLIIT Mozilla Monthly Coding Challenge.

## Available Presets

- developer: Python development workspace.
- security: Defensive security engineering workspace.
- opensource: Open-source contribution workspace.

## Usage

    mozkit list
    mozkit inspect developer
    mozkit plan developer
    mozkit apply developer

## Safety

All generated workspaces exist inside MOXYSHELL's
virtual filesystem.

No physical packages are installed, generated workspace
files are not written to the host filesystem, and no
network connection is required.

Existing workspaces are protected against overwrites.
Incomplete provisioning is rolled back on failure.

## Attribution

This is an independent tribute, not the official
MozKit application or an official Mozilla product.