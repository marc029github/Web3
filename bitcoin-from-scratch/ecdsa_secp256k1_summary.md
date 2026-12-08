# ECDSA Signing and Verification (secp256k1)

## Overview
ECDSA (Elliptic Curve Digital Signature Algorithm) on the secp256k1 curve.

- **Curve order**: \( n \) (a 256-bit prime)
- **Generator point**: \( G \)
- **Private key**: \( e \) (secret scalar, \( 1 \le e < n \))
- **Public key**: \( P = e \cdot G \)
- **Message hash**: \( z \) (integer representation of the hash of the message)

---

## Signer Algorithm

**Inputs**:
- Message (from which the hash \( z \) is computed)
- Private key \( e \)

**Steps**:

1. Compute the hash of the message and interpret it as an integer \( z \).
2. Select a cryptographically secure random nonce \( k \) such that \( 1 \le k < n \).  
   (Must be unique for every signature; never reuse.)
3. Compute the elliptic-curve point  
   \[
   R = k \cdot G
   \]
4. Set  
   \[
   r = R_x \bmod n
   \]
   If \( r = 0 \), go back to step 2 and choose a new \( k \).
5. Compute  
   \[
   s = k^{-1} (z + r \cdot e) \bmod n
   \]
   If \( s = 0 \), go back to step 2 and choose a new \( k \).
6. Output the signature \( (r, s) \).

**Note**: The public key \( P \) and the original message are transmitted or known separately. The verifier recomputes \( z \) from the message.

---

## Verification Algorithm

**Inputs**:
- Message (from which the hash \( z \) is recomputed)
- Public key \( P \)
- Signature \( (r, s) \)

**Steps**:

1. Recompute the hash of the message and interpret it as an integer \( z \).
2. Reject the signature if  
   \[
   r \notin [1, n-1] \quad \text{or} \quad s \notin [1, n-1]
   \]
3. Compute the modular inverse  
   \[
   w = s^{-1} \bmod n
   \]
4. Compute the scalars  
   \[
   \begin{align*}
   u_1 &= (z \cdot w) \bmod n \\
   u_2 &= (r \cdot w) \bmod n
   \end{align*}
   \]
5. Compute the elliptic-curve point  
   \[
   X = u_1 \cdot G + u_2 \cdot P
   \]
6. Let \( x \) be the affine \( x \)-coordinate of \( X \).  
   The signature is **valid** if and only if  
   \[
   x \bmod n = r
   \]
   Otherwise the signature is **invalid**.

---

## Why the verification works

From the signing equation  
\[
s \equiv k^{-1}(z + r \cdot e) \pmod{n}
\]
it follows that  
\[
k \cdot G = u_1 \cdot G + u_2 \cdot P
\]
Hence the point \( X \) recovered by the verifier equals the point \( R \) used by the signer, so their \( x \)-coordinates match modulo \( n \).

---

*Summary of ECDSA on secp256k1 — signing and verification.*
