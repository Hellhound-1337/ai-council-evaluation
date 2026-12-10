"""Local recorder only. Never contacts model providers or invokes a hosted task."""
import argparse
from pathlib import Path

import attended_packets as a


def bounded(path,cap):
    with Path(path).open('rb') as f:
        result=f.read(cap+1)
    a.require(len(result)<=cap,'Input is too large.')
    return result


def main(argv=None):
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_subparsers(dest='mode',required=True)
    prep=mode.add_parser('record-assignment')
    for label in ('request','role','task','model','provider','output'):
        prep.add_argument('--'+label,required=True)
    wrap=mode.add_parser('wrap-raw-reply')
    for label in ('dispatch','raw-reply','output'):
        wrap.add_argument('--'+label,required=True)
    ns=cli.parse_args(argv)
    try:
        if ns.mode=='record-assignment':
            obj=a.quote_dispatch(bounded(ns.request,a.CAP),ns.role,ns.task,ns.model,ns.provider)
        else:
            dispatch=a.read(bounded(ns.dispatch,a.CAP))
            obj=a.wrap_recorded_quote(dispatch,bounded(ns.raw_reply,a.DISPATCH_LIMIT))
        with Path(ns.output).open('xb') as f:
            f.write(a.exact(obj))
        return 0
    except (OSError,UnicodeError,ValueError,TypeError,KeyError,RecursionError) as exc:
        cli.exit(2,'Recorded quote refused: '+str(exc)+'\n')


if __name__=='__main__':
    raise SystemExit(main())
