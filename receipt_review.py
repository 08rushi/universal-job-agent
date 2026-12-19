"""Run on the independent reviewer's machine. Never transfer the signing key."""
import argparse
import getpass
from hashlib import sha256
import json
import os
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from pilot import canonical


def sign(fields, reference, submitted_at, key):
    if not isinstance(key, Ed25519PrivateKey) or not reference.strip():
        raise ValueError("Expected reviewer key and reference")
    if (fields.get("source") != "independently_reviewed_employer_portal"
            or fields.get("receipt_digest") != sha256(reference.encode()).hexdigest()):
        raise ValueError("Employer reference differs")
    proof = {**fields, "submitted_at": submitted_at}
    return {**proof, "signature": key.sign(canonical(proof)).hex()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "sign"))
    args = parser.parse_args()
    os.umask(0o077)
    private = Path(__file__).resolve().parent / "private"
    private.mkdir(mode=0o700, exist_ok=True)
    path = private / "reviewer.pem"
    password = getpass.getpass("Reviewer key passphrase: ").encode()
    if not password:
        parser.error("Passphrase required")
    if args.action == "init":
        key = Ed25519PrivateKey.generate()
        with path.open("xb") as stream:
            stream.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                           serialization.BestAvailableEncryption(password)))
        print(key.public_key().public_bytes_raw().hex())
        return
    key = serialization.load_pem_private_key(path.read_bytes(), password=password)
    with (private / "challenge.json").open("rb") as stream:
        raw = stream.read(16385)
    if len(raw) > 16384:
        parser.error("Oversized challenge")
    fields = json.loads(raw)
    print(json.dumps(fields, indent=2))
    if input("Confirm candidate, job, employer and receipt in the employer portal. Type VERIFIED: ") != "VERIFIED":
        parser.error("No independent confirmation")
    reference = getpass.getpass("Exact employer reference from portal: ")
    stamp = input("Submission time in ISO 8601 with UTC offset: ")
    proof = sign(fields, reference, stamp, key)
    with (private / "receipt.json").open("x", encoding="utf8") as stream:
        json.dump(proof, stream)


if __name__ == "__main__":
    main()
