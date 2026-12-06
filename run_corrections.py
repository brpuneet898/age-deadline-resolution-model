"""Compatibility entry point: verification only, no pilot, no historical evidence overwrite."""
from d1_gate import verify_command, require
import sys

if __name__=='__main__':
    require(__debug__ and sys.version_info>=(3,10),'Python 3.10+ without -O required')
    verify_command()
