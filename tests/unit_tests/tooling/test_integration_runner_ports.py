# Copyright (c) 2026 Huawei Technologies Co., Ltd. All rights reserved.
#
# This source code is licensed under the BSD-style license found in the
# LICENSE file in the root directory of this source tree.

"""CPU contracts for HCCL port precedence in the integration runner."""

import subprocess

import pytest

from tests.integration_tests import OverrideDefinitions
from tests.integration_tests import run_tests as test_executor
from tests.integration_tests.nightly_all_models_test import runner

pytestmark = pytest.mark.tooling


def _capture_child_env(monkeypatch):
    captured = []

    def fake_run_cmd(cmd, env, timeout=None, *, prefix=None):
        captured.append(dict(env))
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr=None)

    monkeypatch.setattr(test_executor, "_run_cmd", fake_run_cmd)
    return captured


def _run_single_and_capture_env(monkeypatch, tmp_path, test_flavor):
    captured = _capture_child_env(monkeypatch)

    def invoke(args, test_list, **kwargs):
        test_executor.run_single_test(test_list[0], args.output_dir)

    monkeypatch.setattr(test_executor, "run_tests", invoke)
    runner.run_single(test_flavor, output_dir=tmp_path / "out")

    assert len(captured) == 1
    return captured[0]


@pytest.mark.parametrize("ngpu", [1, 2, 4, 8])
def test_single_node_runner_keeps_dispatcher_hccl_port(monkeypatch, tmp_path, ngpu):
    monkeypatch.setenv("LITE_CI_HCCL_IF_BASE_PORT", "30160")
    monkeypatch.setenv("LITE_CI_MASTER_PORT", "31234")
    monkeypatch.setenv("LITE_CI_HCCL_HOST_PORT_RANGE", "24256-24319")
    monkeypatch.setenv("LITE_CI_HCCL_NPU_PORT_RANGE", "28256-28319")
    test_flavor = OverrideDefinitions(
        test_name="dispatcher_ports",
        ngpu=ngpu,
        check_loss=False,
        env_vars={"MASTER_PORT": "6316", "HCCL_IF_BASE_PORT": "61000"},
    )

    env = _run_single_and_capture_env(monkeypatch, tmp_path, test_flavor)
    assert env["HCCL_IF_BASE_PORT"] == "30160"
    assert env["MASTER_PORT"] == "31234"
    assert env["HCCL_HOST_SOCKET_PORT_RANGE"] == "24256-24319"
    assert env["HCCL_NPU_SOCKET_PORT_RANGE"] == "28256-28319"


@pytest.mark.parametrize("ngpu", [2, 4])
def test_single_node_runner_keeps_case_hccl_port_without_dispatcher(monkeypatch, tmp_path, ngpu):
    for key in (
        "LITE_CI_MASTER_PORT",
        "LITE_CI_HCCL_IF_BASE_PORT",
        "LITE_CI_HCCL_HOST_PORT_RANGE",
        "LITE_CI_HCCL_NPU_PORT_RANGE",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("HCCL_IF_BASE_PORT", "52341")
    test_flavor = OverrideDefinitions(
        test_name="case_port",
        ngpu=ngpu,
        check_loss=False,
        env_vars={"HCCL_IF_BASE_PORT": "32000"},
    )

    env = _run_single_and_capture_env(monkeypatch, tmp_path, test_flavor)
    assert env["HCCL_IF_BASE_PORT"] == "32000"


@pytest.mark.parametrize(("ngpu", "expected"), [(1, None), (2, None), (4, "61000"), (8, "61000")])
def test_run_single_test_keeps_default_hccl_port_isolation(monkeypatch, tmp_path, ngpu, expected):
    monkeypatch.setenv("HCCL_IF_BASE_PORT", "52341")
    captured = _capture_child_env(monkeypatch)
    test_flavor = OverrideDefinitions(test_name="default_port", ngpu=ngpu, check_loss=False)

    test_executor.run_single_test(test_flavor, str(tmp_path))

    assert len(captured) == 1
    assert captured[0].get("HCCL_IF_BASE_PORT") == expected
