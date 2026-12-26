import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from chain_client import format_eth

def test_format_eth_preserves_wei_precision():
    wei = 5992277369643463469
    text = format_eth(wei)
    whole, frac = text.split(".")
    reconstructed = int(whole) * 10**18 + int(frac.ljust(18, "0"))
    assert reconstructed == wei
    assert text == "5.992277369643463469"
