# Copyright (c) Meta Platforms, Inc. and affiliates.
# All rights reserved.

# This source code is licensed under the license found in the
# LICENSE file in the root directory of this source tree.

"""Vendored SAM2 runtime used only by FireForge's FATE-SAM integration.

Hydra is initialized in :mod:`build_sam` with a context manager so importing
this package does not mutate process-global Hydra state.
"""
