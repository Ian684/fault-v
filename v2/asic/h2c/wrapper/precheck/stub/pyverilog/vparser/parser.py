"""Lets cf_precheck be imported without pyverilog. Its only user, the gpio_defines check, is done by ../../../../gpio_defines.py instead."""


class ParseError(Exception):
    pass


def parse(*_):
    raise RuntimeError("pyverilog is not installed")
