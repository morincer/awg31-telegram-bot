"""Promises of the issued config that the end-to-end tests of the bot do not already pin."""

import random

import pytest

from awg31_bot import clientconf
from awg31_bot.service import Service

from . import app_reader
from .conftest import parse_conf


@pytest.fixture
def svc(config, iface):
    return Service(config, iface)


async def test_a_config_with_three_real_size_i_packets_fits_one_telegram_message(svc):
    issued = await svc.add("phone")
    assert len(issued.link) <= 4096


async def test_the_app_joins_the_qr_series_in_whatever_order_it_is_scanned(svc):
    issued = await svc.add("phone")
    shuffled = issued.qr_chunks[:]
    random.Random(1).shuffle(shuffled)
    assert app_reader.read_qr_series(shuffled) == app_reader.read_link(issued.link)


async def test_the_app_does_not_import_a_series_with_a_code_missing(svc):
    issued = await svc.add("phone")
    with pytest.raises(app_reader.ImportError_):
        app_reader.read_qr_series(issued.qr_chunks[:-1])


async def test_the_server_private_key_never_reaches_a_client(svc, iface):
    issued = await svc.add("phone")
    assert iface.private_key not in issued.conf
    assert iface.private_key not in str(app_reader.read_link(issued.link))


KEY = "A" * 43 + "="


def test_the_private_key_of_a_client_conf_is_found_in_the_interface_section():
    conf = f"[Interface]\nPrivateKey = {KEY}\nAddress = 10.66.66.2/32\n\n[Peer]\nPublicKey = {'B' * 43}=\n"
    assert clientconf.parse_private_key(conf) == KEY


@pytest.mark.parametrize(
    "conf",
    [
        "[Interface]\nAddress = 10.66.66.2/32\n",
        # A key outside [Interface] is not the device's own
        f"[Interface]\nAddress = 10.66.66.2/32\n\n[Peer]\nPrivateKey = {KEY}\n",
        f"[Interface]\nPrivateKey = {KEY[:-1]}\n",
        "",
    ],
)
def test_a_conf_without_the_key_of_the_interface_is_refused(conf):
    with pytest.raises(ValueError):
        clientconf.parse_private_key(conf)


def test_a_trailing_space_and_a_comment_are_not_part_of_the_key():
    assert clientconf.parse_private_key(f"[Interface]\nPrivateKey = {KEY}   # the phone\n") == KEY
    assert clientconf.parse_private_key(f"[Interface]\nPrivateKey={KEY}\t\n") == KEY


async def test_the_client_config_names_no_server_port_or_key_of_its_own(svc):
    interface = parse_conf((await svc.add("phone")).conf)["Interface"]
    # A client listens on no fixed port and has one private key, its own
    assert "ListenPort" not in interface
    assert list(interface).count("PrivateKey") == 1
