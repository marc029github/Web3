from secrets import randbelow
import hashlib
import hmac

# secp256k1 parameters
P = 2**256 - 2**32 - 977
A = 0
B = 7
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

class FieldElement:

    def __init__(self, num, prime):
        if num >= prime or num < 0:
            error = 'Num {} not in field range 0 to {}'.format(
                num, prime - 1)
            raise ValueError(error)
        self.num = num
        self.prime = prime

    def __repr__(self):
        return 'FieldElement_{}({})'.format(self.prime, self.num)

    def __eq__(self, other):
        if other is None:
            return False
        return self.num == other.num and self.prime == other.prime

    def __ne__(self, other):
        # this should be the inverse of the == operator
        return not (self == other)

    def __add__(self, other):
        if self.prime != other.prime:
            raise TypeError('Cannot add two numbers in different Fields')
        # self.num and other.num are the actual values
        # self.prime is what we need to mod against
        num = (self.num + other.num) % self.prime
        # We return an element of the same class
        return self.__class__(num, self.prime)

    def __sub__(self, other):
        if self.prime != other.prime:
            raise TypeError('Cannot subtract two numbers in different Fields')
        # self.num and other.num are the actual values
        # self.prime is what we need to mod against
        num = (self.num - other.num) % self.prime
        # We return an element of the same class
        return self.__class__(num, self.prime)

    def __mul__(self, other):
        if self.prime != other.prime:
            raise TypeError('Cannot multiply two numbers in different Fields')
        # self.num and other.num are the actual values
        # self.prime is what we need to mod against
        num = (self.num * other.num) % self.prime
        # We return an element of the same class
        return self.__class__(num, self.prime)

    def __rmul__(self, coefficient):
        num = (self.num * coefficient) % self.prime
        return self.__class__(num, self.prime)

    def __pow__(self, exponent):
        n = exponent % (self.prime - 1)
        num = pow(self.num, n, self.prime)
        return self.__class__(num, self.prime)

    def __truediv__(self, other):
        if self.prime != other.prime:
            raise TypeError('Cannot divide two numbers in different Fields')
        # self.num and other.num are the actual values
        # self.prime is what we need to mod against
        # use fermat's little theorem:
        # self.num**(p-1) % p == 1
        # this means:
        # 1/n == pow(n, p-2, p)
        num = (self.num * pow(other.num, self.prime - 2, self.prime)) % self.prime
        # We return an element of the same class
        return self.__class__(num, self.prime)

class Point:

    def __init__(self, x, y, a, b):
        self.a = a
        self.b = b
        self.x = x
        self.y = y
        # end::source1[]
        # tag::source2[]
        if self.x is None and self.y is None:  # <1>
            return
        # end::source2[]
        # tag::source1[]
        if self.y**2 != self.x**3 + a * x + b:  # <1>
            raise ValueError('({}, {}) is not on the curve'.format(x, y))

    def __eq__(self, other):  # <2>
        return self.x == other.x and self.y == other.y \
            and self.a == other.a and self.b == other.b
    # end::source1[]

    def __ne__(self, other):
        # this should be the inverse of the == operator
        raise NotImplementedError

    def __repr__(self):
        if self.x is None:
            return 'Point(infinity)'
        else:
            return 'Point({},{})_{}_{}'.format(self.x, self.y, self.a, self.b)

    # tag::source3[]
    def __add__(self, other):  # <2>
        if self.a != other.a or self.b != other.b:
            raise TypeError('Points {}, {} are not on the same curve'.format
            (self, other))

        if self.x is None:  # <3>
            return other
        if other.x is None:  # <4>
            return self
        # end::source3[]

        # Case 1: self.x == other.x, self.y != other.y
        # Result is point at infinity
        if (self.x == other.x and self.y != other.y):
            return self.__class__(None, None, self.a, self.b)

        # Case 2: self.x ≠ other.x
        # Formula (x3,y3)==(x1,y1)+(x2,y2)
        # s=(y2-y1)/(x2-x1)
        # x3=s**2-x1-x2
        # y3=s*(x1-x3)-y1
        if (self.x != other.x):
            s = (other.y - self.y)/(other.x - self.x)
            x3 = s**2 - self.x - other.x
            y3 = s*(self.x - x3) - self.y
            return self.__class__(x3, y3, self.a, self.b)

        # Case 3: self == other
        # Formula (x3,y3)=(x1,y1)+(x1,y1)
        # s=(3*x1**2+a)/(2*y1)
        # x3=s**2-2*x1
        # y3=s*(x1-x3)-y1
        if (self == other):
            s = (3 * self.x**2 + self.a) / (2 * self.y)
            x3 = s**2 - 2 * self.x
            y3 = s * (self.x - x3) - self.y
            return self.__class__(x3, y3, self.a, self.b)
        
        raise NotImplementedError

    def __rmul__(self, coefficient):
        coef = coefficient
        current = self
        result = self.__class__(None, None, self.a, self.b)
        while coef:
            if coef & 1:
                result += current
            current += current
            coef >>= 1
        return result

class S256Field(FieldElement):
    def __init__(self, num, prime=None):
        super().__init__(num=num, prime=P)
    def __repr__(self):
        return '{:x}'.format(self.num).zfill(64)

class Signature:
    """ECDSA signature (r, s) on secp256k1."""

    def __init__(self, r, s):
        self.r = r
        self.s = s

    def __repr__(self):
        return 'Signature({:x},{:x})'.format(self.r, self.s)

class S256Point(Point):
    def __init__(self, x, y, a=None, b=None):
        a, b = S256Field(A), S256Field(B)
        if type(x) == int:
            super().__init__(x=S256Field(x), y=S256Field(y), a=a, b=b)
        else:
            super().__init__(x=x, y=y, a=a, b=b)

    def __rmul__(self, coefficient):
        coef = coefficient % N
        return super().__rmul__(coef)

    def verify(self, z, sig):
        """Verify ECDSA signature sig=(r,s) for message hash z. self is public key P."""
        # reject if r or s not in [1, n-1]
        if not (1 <= sig.r < N) or not (1 <= sig.s < N):
            return False
        if sig.s > N // 2:
            return False
        # w = s^{-1} mod n
        w = pow(sig.s, N - 2, N)
        # u1 = z*w mod n, u2 = r*w mod n
        u1 = (z * w) % N
        u2 = (sig.r * w) % N
        # X = u1*G + u2*P
        X = u1 * G + u2 * self
        if X.x is None:
            return False
        # valid iff X_x mod n == r
        return (X.x.num % N) == sig.r

G = S256Point(
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8,
)

class PrivateKey:
    """secp256k1 private key e; public key is e*G."""

    def __init__(self, e):
        self.e = e
        self.point = e * G

    def sign(self, z, k=None, type='deterministic'):
        """Create Signature (r, s) for hash z. k is random in [1, n) unless given."""
        while True:
            if k is None:
                if type == 'deterministic':
                    k = self.deterministic_k(z)
                else:
                    k = randbelow(N - 1) + 1  # 1 <= k < n
            # R = k*G, r = R_x mod n
            R = k * G
            r = R.x.num % N
            if r == 0:
                k = None
                continue
            # s = k^{-1} (z + r*e) mod n
            k_inv = pow(k, N - 2, N)
            s = (k_inv * (z + r * self.e)) % N
            if s > N / 2:
                s = N - s
            if s == 0:
                k = None
                continue
            return Signature(r, s)
        
    def deterministic_k(self, z):
        k = b'\x00' * 32
        v = b'\x01' * 32
        if z > N:
            z -= N
        z_bytes = z.to_bytes(32, 'big')
        sec_bytes = self.e.to_bytes(32, 'big')
        s256 = hashlib.sha256
        k = hmac.new(k, v + b'\x00' + sec_bytes + z_bytes, s256).digest()
        v = hmac.new(k, v, s256).digest()
        k = hmac.new(k, v + b'\x01' + sec_bytes + z_bytes, s256).digest()
        v = hmac.new(k, v, s256).digest()
        while True:
            v = hmac.new(k, v, s256).digest()
            candidate = int.from_bytes(v, 'big') % N
            if candidate >= 1 and candidate < N:
                return candidate
            k = hmac.new(k, v + b'\x00', s256).digest()
            v = hmac.new(k, v, s256).digest()
            
"""One y for y^2 = x^3 + a*x + b over F_p. Needs p ≡ 3 (mod 4)."""
def Y(x, a, b):
    rhs = x**3 + a * x + b
    p = x.prime
    if p % 4 != 3:
        raise ValueError('Y() only supports primes with p ≡ 3 (mod 4)')
    y = rhs ** ((p + 1) // 4)  # modular square root
    if y**2 != rhs:
        raise ValueError('no square root: ({}) is not an x on the curve'.format(x))
    return y  # the other root is FieldElement((-y.num) % p, p)

"""Number of points on y^2 = x^3 + a*x + b over F_p (including infinity).

For each x in 0..p-1, count how many y satisfy the curve equation (0, 1, or 2),
then add 1 for the point at infinity. That total is the group order N.

N is near p+1 (Hasse: |N - (p+1)| <= 2*sqrt(p)), but N is not p+1 and
infinity is just one point, not "p+1".

The order n of a generator G divides N: N = h * n (h = cofactor).
For secp256k1, h = 1, so n = N; that value is a known curve constant
(our module-level N). Brute-force counting only works for small p;
for secp256k1 (~2^256 points) we never run this loop — we use the
published order instead.
"""
def curve_order(a, b):
    if a.prime != b.prime:
        raise TypeError('a and b are not in the same field')
    p = a.prime
    n = 1  # infinity
    for i in range(p):
        x = FieldElement(i, p)
        rhs = x**3 + a * x + b
        if rhs.num == 0:
            n += 1
            continue
        # quadratic residue test: rhs^{(p-1)/2} ≡ 1 (mod p)
        if rhs ** ((p - 1) // 2) == FieldElement(1, p):
            n += 2
    return n


'''
 Conceptual tests
'''
prime = 223
a = FieldElement(num=0, prime=prime)
b = FieldElement(num=7, prime=prime)
print("Order of the curve: ", curve_order(a, b))
x1 = FieldElement(192, prime)
y1 = Y(x1, a, b)
P1 = Point(x=x1, y=y1, a=a, b=b)
x2 = FieldElement(17, prime)
y2 = Y(x2, a, b)
P2 = Point(x=x2, y=y2, a=a, b=b)
print("P1 + P2: ", P1 + P2)
print(2*P1)
print(21*P1)
print(100*P1)
print(42*P1)

'''
 ECDSA tests for secp256k1
'''
# Private key
e = 0x838292a902839479283482de3429283482de3429283482de3429283482de342

# secp256k1 ECDSA sign / verify demo
z = 0x27e26d5cafdb83f7cbfd85568d07949b23fa1b7d4213978d49f01d35174bd2a0
pk = PrivateKey(e)
sig = pk.sign(z)  # k chosen randomly
print("Testing ECDSA sign / verify for secp256k1")
print("Private key:", hex(pk.e))
print("message hash:", hex(z))
print("Public key:", hex(pk.point.x.num), hex(pk.point.y.num))
print("sig:", hex(sig.r), hex(sig.s))
print("verify:", pk.point.verify(z, sig))
print("n*G:", hex(N * G.x.num), hex(N * G.y.num))
print("--------------------------------")
print("")
print("")

'''
 Real test with deterministic k
 Enter a message to sign, the sign
 and send. The receiver will verify the signature
 and the public key.
'''
# Sender side
print("Testing ECDSA sign / verify for secp256k1 with deterministic k")
raw_e = input("Enter the private key of the sender (hex), or press enter for default: ").strip()
if raw_e:
    e = int(raw_e, 16)
message = input("Now enter a message to sign: ")
z = int.from_bytes(hashlib.sha256(message.encode('utf-8')).digest(), 'big')
sender = PrivateKey(e)
sig = sender.sign(z, type='deterministic')
print("Sender public key x:", hex(sender.point.x.num))
print("Sender public key y:", hex(sender.point.y.num))
print("Signature r:", hex(sig.r))
print("Signature s:", hex(sig.s))

# Receiver side (only needs message, pubkey, r, s — recomputes z)
print("Receiver side. Enter sender public key x and y (hex), or press enter for default.")
raw_xy = input("Public key (x y), or empty: ").strip()
if raw_xy:
    x_hex, y_hex = raw_xy.split()
    pubkey = S256Point(int(x_hex, 16), int(y_hex, 16))
else:
    pubkey = sender.point
z_recv = int.from_bytes(hashlib.sha256(message.encode('utf-8')).digest(), 'big')
print("Receiver verify:", pubkey.verify(z_recv, sig))
print("Original message:", message)