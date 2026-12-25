"""List or fetch single members of a remote zip using HTTP range requests.

Usage: remote_zip.py URL                     list members
       remote_zip.py URL MEMBER OUT_PATH     fetch one member, still compressed on the wire
"""
import io
import shutil
import sys
import urllib.request
import zipfile


class HttpFile(io.RawIOBase):
    def __init__(self, url):
        self.url, self.pos = url, 0
        head = urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30)
        self.size = int(head.headers["Content-Length"])

    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos

    def seek(self, off, whence=0):
        self.pos = {0: 0, 1: self.pos, 2: self.size}[whence] + off
        return self.pos

    def readinto(self, buf):
        if self.pos >= self.size:
            return 0
        end = min(self.pos + len(buf), self.size) - 1
        req = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{end}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            if r.status != 206:
                raise IOError("server ignored the range request")
            data = r.read()
        buf[: len(data)] = data
        self.pos += len(data)
        return len(data)


def main():
    z = zipfile.ZipFile(io.BufferedReader(HttpFile(sys.argv[1]), buffer_size=8 << 20))
    if len(sys.argv) == 2:
        for i in z.infolist():
            print(f"{i.compress_size:>12} {i.file_size:>12} {i.filename}")
        return
    with z.open(sys.argv[2]) as src, open(sys.argv[3], "wb") as dst:  # zipfile checks the CRC
        shutil.copyfileobj(src, dst, 1 << 20)


if __name__ == "__main__":
    main()
