"""Check requested labels and preserve unrelated share identities and paths."""
from mornye.core.network_paths import Mount, describe_shares

mounts = [
    Mount('nas.example.com', 'music', '/home/mornye/music-downloads/usenet-music', 'nfs4'),
    Mount('nas.example.com', 'music', '/home/mornye/music-downloads/main-library', 'nfs4'),
    Mount('nas.example.com', 'music', '/other/music', 'nfs4'),
]
shares = describe_shares(mounts)
assert [s['label'] for s in shares] == [
    'usenet on nas.example.com',
    'main library on nas.example.com',
    'music on nas.example.com',
]
assert [s['path'] for s in shares] == [m.mount_point for m in mounts]
assert all(s['type'] == 'nfs4' and s['url'] == '' for s in shares)
print('Music source labels and unchanged share paths verified')
