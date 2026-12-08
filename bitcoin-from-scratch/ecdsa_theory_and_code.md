# ECDSA on secp256k1 — Theory and `crypto.py`

This note keeps the ECDSA theory from the secp256k1 summary and maps each step onto the implementation in [`crypto.py`](crypto.py).

---

## Overview

ECDSA (Elliptic Curve Digital Signature Algorithm) on the **secp256k1** curve.

| Concept | Symbol | In `crypto.py` |
|--------|--------|----------------|
| Field prime | \(p\) | `P = 2**256 - 2**32 - 977` |
| Curve | \(y^2 = x^3 + ax + b\) | `A = 0`, `B = 7` |
| Curve / group order | \(n\) | `N = 0xFFFFFFFF…4141` |
| Generator | \(G\) | module-level `G` (`S256Point`) |
| Private key | \(e\) (\(1 \le e < n\)) | `PrivateKey.e` |
| Public key | \(P = e \cdot G\) | `PrivateKey.point` |
| Message hash | \(z\) | integer passed to `sign` / `verify` |
| Signature | \((r, s)\) | `Signature(r, s)` |

Supporting types:

- `FieldElement` / `S256Field` — arithmetic mod \(p\)
- `Point` / `S256Point` — curve points and addition; `S256Point.__rmul__` does scalar mult mod \(n\)
- Infinity — `Point(None, None, …)` (identity for addition)

Signing proves knowledge of \(e\) without revealing it. It does **not** encrypt the message: the message stays readable; \((r,s)\) only authenticates it.

---

## Signer algorithm (theory)

**Inputs:** message (→ hash \(z\)), private key \(e\).

1. Hash the message; interpret the digest as integer \(z\).
2. Choose nonce \(k\) with \(1 \le k < n\) (unique per signature; never reuse with the same key).
3. \(R = k \cdot G\)
4. \(r = R_x \bmod n\). If \(r = 0\), go back to step 2.
5. \(s = k^{-1}(z + r \cdot e) \bmod n\). If \(s = 0\), go back to step 2.
6. Output \((r, s)\).

The verifier gets the **message**, the **public key** \(P\), and \((r,s)\). They **recompute** \(z\) from the message (they are not given \(z\) as the source of truth).

---

## Signer in `crypto.py`

### Building \(z\) (outside `sign`)

`PrivateKey.sign` expects \(z\) already computed. Example from the demo:

```python
z = int.from_bytes(hashlib.sha256(message.encode('utf-8')).digest(), 'big')
sig = PrivateKey(e).sign(z, type='deterministic')
```

In Bitcoin later, \(z\) comes from the transaction **sighash**, not from a free-form string — same ECDSA, different preimage.

### `PrivateKey.sign` ↔ theory steps

```python
def sign(self, z, k=None, type='deterministic'):
    while True:
        if k is None:
            if type == 'deterministic':
                k = self.deterministic_k(z)      # step 2 (RFC 6979)
            else:
                k = randbelow(N - 1) + 1         # step 2 (CSPRNG)

        R = k * G                                # step 3
        r = R.x.num % N                          # step 4
        if r == 0:
            k = None
            continue

        k_inv = pow(k, N - 2, N)                 # k^{-1} mod n (Fermat)
        s = (k_inv * (z + r * self.e)) % N       # step 5
        if s > N / 2:                            # low-s (Bitcoin canonical)
            s = N - s
        if s == 0:
            k = None
            continue
        return Signature(r, s)                   # step 6
```

Notes:

- `pow(k, N - 2, N)` is \(k^{-1} \bmod n\) because \(n\) is prime (\(k^{n-2} \equiv k^{-1}\)).
- **Low-\(s\)**: if \((r,s)\) is valid, so is \((r, n-s)\). Forcing \(s \le n/2\) removes malleability (BIP62-style). Optional for pure ECDSA; useful for Bitcoin-like policy.

### Choosing \(k\): random vs deterministic

| Mode | Code | Idea |
|------|------|------|
| Random | `type='random'` → `secrets.randbelow` | OS CSPRNG; must never repeat \(k\) for the same \(e\) |
| Deterministic | `type='deterministic'` (default) → `deterministic_k(z)` | RFC 6979: \(k\) derived from \((e,z)\) via HMAC-SHA256 |

Same \((e,z)\) ⇒ same deterministic \(k\) ⇒ same \((r,s)\). Different message ⇒ different \(z\) ⇒ different \(k\).

---

## Deterministic \(k\) (RFC 6979) in `deterministic_k`

Goal: produce \(k \in [1,n)\) without a random RNG, yet still unpredictable to anyone who does not know \(e\).

### HMAC reminder

\(\mathrm{HMAC}(K, m)\) is a keyed hash (here HMAC-SHA256). Output depends on secret key material and the message bits.

### Procedure in code

```python
def deterministic_k(self, z):
    k = b'\x00' * 32                    # HMAC key state (not the ECDSA nonce yet)
    v = b'\x01' * 32                    # HMAC data state
    if z > N:
        z -= N
    z_bytes = z.to_bytes(32, 'big')
    sec_bytes = self.e.to_bytes(32, 'big')
    s256 = hashlib.sha256

    # Mix private key and message hash into HMAC state
    k = hmac.new(k, v + b'\x00' + sec_bytes + z_bytes, s256).digest()
    v = hmac.new(k, v, s256).digest()   # v := HMAC(k, v)  — not v+1
    k = hmac.new(k, v + b'\x01' + sec_bytes + z_bytes, s256).digest()
    v = hmac.new(k, v, s256).digest()

    while True:
        v = hmac.new(k, v, s256).digest()
        candidate = int.from_bytes(v, 'big') % N
        if candidate >= 1 and candidate < N:
            return candidate            # this candidate is the ECDSA nonce k
        k = hmac.new(k, v + b'\x00', s256).digest()
        v = hmac.new(k, v, s256).digest()
```

How to read it:

1. Initialize HMAC key `k` and block `v`.
2. Two setup rounds tag the input with `0x00` then `0x01`, each including **secret** `e` and hash \(z\).
3. `v` is **advanced** by `v = HMAC(k, v)`, not by integer increment.
4. Interpret `v` as an integer mod \(n\); if it lies in \(1..n-1\), return it as the nonce.
5. Otherwise reseed and try again.

The variable name `k` inside this function is the **HMAC key**; the returned `candidate` is the ECDSA nonce used in \(R = k\cdot G\).

---

## Verification algorithm (theory)

**Inputs:** message (→ \(z\)), public key \(P\), signature \((r,s)\).

1. Recompute \(z\) from the message.
2. Reject if \(r \notin [1,n-1]\) or \(s \notin [1,n-1]\).
3. \(w = s^{-1} \bmod n\)
4. \(u_1 = zw \bmod n\), \(u_2 = rw \bmod n\)
5. \(X = u_1\cdot G + u_2\cdot P\)
6. Valid iff \(X_x \bmod n = r\) (and \(X\) is not infinity).

---

## Verification in `crypto.py`

`self` in `S256Point.verify` **is** the public key \(P\):

```python
def verify(self, z, sig):
    if not (1 <= sig.r < N) or not (1 <= sig.s < N):
        return False
    if sig.s > N // 2:                 # reject high-s if enforcing low-s
        return False
    w = pow(sig.s, N - 2, N)           # s^{-1} mod n
    u1 = (z * w) % N
    u2 = (sig.r * w) % N
    X = u1 * G + u2 * self             # self == P
    if X.x is None:
        return False
    return (X.x.num % N) == sig.r
```

Call pattern:

```python
pubkey.verify(z, Signature(r, s))
# or: sender.point.verify(z, sig)
```

If the signer normalizes to low-\(s\), the verifier’s `sig.s > N // 2` check stays consistent. Pure math ECDSA would still accept \(n-s\) without that check.

---

## Why verification works

From signing:

\[
s \equiv k^{-1}(z + r e) \pmod{n}
\quad\Rightarrow\quad
k \equiv s^{-1}(z + r e) \pmod{n}
\]

Then

\[
k\cdot G = (zs^{-1})G + (rs^{-1})(eG) = u_1 G + u_2 P
\]

So the verifier’s \(X\) equals the signer’s \(R\), and \(X_x \bmod n = r\).

---

## What is transmitted (real use)

| Send | Do not send |
|------|-------------|
| Message (or Bitcoin tx) | Private key \(e\) |
| Public key \(P\) (or address / commitment to it) | Nonce \(k\) |
| Signature \((r,s)\) | Relying on \(z\) alone without the message |

Receiver: recompute \(z = H(\text{message})\), then `P.verify(z, sig)`.

ECDSA authenticates **source and integrity**. It does not hide the message; encryption is a separate layer.

---

## Quick map: theory symbol → code

| Theory | Code |
|--------|------|
| \(n\) | `N` |
| \(G\) | `G` |
| \(e\) | `PrivateKey.e` |
| \(P = eG\) | `PrivateKey.point` |
| \(z\) | `z` argument |
| \(k\) | `deterministic_k(z)` or `randbelow` |
| \(R = kG\) | `R = k * G` |
| \(r\) | `r` / `sig.r` |
| \(s\) | `s` / `sig.s` |
| \(w = s^{-1}\) | `pow(sig.s, N-2, N)` |
| \(X = u_1G + u_2P\) | `u1 * G + u2 * self` |

---

*Theory from the secp256k1 ECDSA summary; application notes refer to `crypto.py` in this project.*
