#!/bin/sh
# offline.sh COMMAND...: starts it where it cannot open a connection, or does not start it.
# For the Faust compiler, which fetches every name with http:// or https:// in it and has no option against that.
case $(uname) in
  Darwin)                       # nor ask a system service, which might look up the name of a host
    exec /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)(deny mach-lookup)' "$@" ;;
  Linux)                        # a network of its own with nothing in it, and no /run, where services that look up names listen
    exec unshare --map-root-user --net --mount sh -c 'mount -t tmpfs none /run && exec "$@"' sh "$@" ;;
esac
echo "offline.sh: not started, because no way is known to keep it off the network on $(uname): $1" >&2
exit 126
