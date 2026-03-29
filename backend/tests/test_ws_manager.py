"""Tests for ws_manager.py — TC-WS-01 through TC-WS-05."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from app.ws_manager import WebSocketManager


@pytest.fixture
def manager():
    return WebSocketManager()


def _mock_ws() -> AsyncMock:
    ws = AsyncMock()
    ws.accept = AsyncMock()
    ws.send_json = AsyncMock()
    return ws


@pytest.mark.asyncio
async def test_connect_accepts_and_registers(manager):
    """TC-WS-01"""
    ws = _mock_ws()
    await manager.connect("job1", ws)
    ws.accept.assert_awaited_once()
    assert ws in manager._connections["job1"]


@pytest.mark.asyncio
async def test_broadcast_sends_to_all(manager):
    """TC-WS-02"""
    ws1 = _mock_ws()
    ws2 = _mock_ws()
    await manager.connect("job1", ws1)
    await manager.connect("job1", ws2)

    await manager.broadcast("job1", {"type": "test"})
    ws1.send_json.assert_awaited_once_with({"type": "test"})
    ws2.send_json.assert_awaited_once_with({"type": "test"})


@pytest.mark.asyncio
async def test_broadcast_only_targets_correct_job(manager):
    """TC-WS-03"""
    ws_a = _mock_ws()
    ws_b = _mock_ws()
    await manager.connect("job_a", ws_a)
    await manager.connect("job_b", ws_b)

    await manager.broadcast("job_a", {"type": "test"})
    ws_a.send_json.assert_awaited_once()
    ws_b.send_json.assert_not_awaited()


@pytest.mark.asyncio
async def test_broadcast_handles_closed_socket(manager):
    """TC-WS-04"""
    ws1 = _mock_ws()
    ws2 = _mock_ws()
    ws1.send_json.side_effect = RuntimeError("connection closed")
    await manager.connect("job1", ws1)
    await manager.connect("job1", ws2)

    await manager.broadcast("job1", {"type": "test"})
    # ws1 failed but ws2 still received the message
    ws2.send_json.assert_awaited_once_with({"type": "test"})


@pytest.mark.asyncio
async def test_disconnect_removes_connection(manager):
    """TC-WS-05"""
    ws = _mock_ws()
    await manager.connect("job1", ws)
    manager.disconnect("job1", ws)

    await manager.broadcast("job1", {"data": 1})
    ws.send_json.assert_not_awaited()
