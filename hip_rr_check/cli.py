import os
import sys


LIMIT = 262144


def ascii_letters(text):
    return bool(text) and all('A' <= c <= 'Z' or 'a' <= c <= 'z' for c in text)


def fold(text):
    return ''.join(chr(ord(c) + 32) if 'A' <= c <= 'Z' else c for c in text)


def digits(text):
    return bool(text) and all('0' <= c <= '9' for c in text)


def escape_end(text, index):
    """Return the position after an escape, or after its backslash if invalid."""
    if index + 1 == len(text):
        return index + 1
    if '0' <= text[index + 1] <= '9':
        part = text[index + 1:index + 4]
        return index + 4 if len(part) == 3 and digits(part) else index + 1
    return index + 2


def without_comment(text):
    index = 0
    while index < len(text):
        if text[index] == ';':
            return text[:index]
        if text[index] == '\\':
            index = escape_end(text, index)
        else:
            index += 1
    return text


def valid_name(name):
    if name == '.':
        return True
    start = 0
    index = 0
    while index < len(name):
        char = name[index]
        if char == '\\':
            end = escape_end(name, index)
            if end == index + 1:
                return False
            if end == index + 4 and int(name[index + 1:end]) > 255:
                return False
            index = end
        elif char == '.':
            if index == start or name[start:index] == '@':
                return False
            start = index + 1
            index += 1
        else:
            index += 1
    return start == len(name) or (start < len(name) and name[start:] != '@')


def valid_key(key):
    if not key or len(key) % 4 or len(key) > 87380:
        return False
    pad = len(key) - len(key.rstrip('='))
    if pad > 2:
        return False
    body = key[:-pad] if pad else key
    if not all('A' <= c <= 'Z' or 'a' <= c <= 'z' or '0' <= c <= '9' or c in '+/' for c in body):
        return False
    size = len(key) // 4 * 3 - pad
    return 1 <= size <= 65535


def check_bytes(data):
    if len(data) > LIMIT:
        return 'error too-long'
    if b'\x00' in data:
        return 'error bad-encoding'
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        return 'error bad-encoding'
    if text.endswith('\n'):
        text = text[:-1]
    if any(c != '\t' and not (' ' <= c <= '~') or c in '()' for c in text):
        return 'error bad-shape'
    text = without_comment(text)
    # Only space and tab are separators.
    tokens = [part for part in text.replace('\t', ' ').split(' ') if part]
    if tokens and ascii_letters(tokens[0]):
        if fold(tokens[0]) != 'hip':
            return 'error bad-type'
        tokens.pop(0)
    if len(tokens) < 3:
        return 'error bad-shape'
    algorithm, hit, key = tokens[:3]
    if len(algorithm) > 3 or not digits(algorithm) or int(algorithm) > 255:
        return 'error bad-algorithm'
    if not 2 <= len(hit) <= 510 or len(hit) % 2 or not all('0' <= c <= '9' or 'A' <= c <= 'F' for c in hit):
        return 'error bad-hit'
    if not valid_key(key):
        return 'error bad-key'
    if not all(valid_name(name) for name in tokens[3:]):
        return 'error bad-rvs'
    if int(algorithm) not in (1, 2, 3, 4):
        return 'info unknown-algorithm'
    return ''


def main():
    if len(sys.argv) != 2:
        sys.stderr.write('usage\n')
        return 2
    fd = None
    try:
        fd = 0 if sys.argv[1] == '-' else os.open(sys.argv[1], os.O_RDONLY)
        chunks = []
        remaining = LIMIT + 1
        while remaining:
            chunk = os.read(fd, remaining)
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
    except OSError:
        sys.stderr.write('unreadable\n')
        return 2
    finally:
        if fd is not None and sys.argv[1] != '-':
            try:
                os.close(fd)
            except OSError:
                pass
    result = check_bytes(b''.join(chunks))
    if result:
        sys.stdout.write(result + '\n')
    return 1 if result.startswith('error ') else 0


if __name__ == '__main__':
    sys.exit(main())
