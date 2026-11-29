"""Generate a reproducible PDF/A test input with 120 unembedded font instances."""
import sys
from pathlib import Path
from make_archival_input import pdf_objects


def location_input(pages=120):
    xmp = b"""<?xpacket begin=" " id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
<rdf:Description rdf:about="" xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/"
pdfaid:part="1" pdfaid:conformance="B"/></rdf:RDF></x:xmpmeta><?xpacket end="w"?>"""
    kids = " ".join(f"{4 + 3 * index} 0 R" for index in range(pages))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R /Metadata 3 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {pages} >>".encode(),
        f"<< /Type /Metadata /Subtype /XML /Length {len(xmp)} >>\nstream\n".encode() + xmp + b"\nendstream",
    ]
    for index in range(pages):
        page = 4 + 3 * index
        contents = f"BT /F1 16 Tf 30 100 Td (ODAR location fixture page {index + 1}) Tj ET".encode()
        objects.extend((
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Resources "
            f"<< /Font << /F1 {page + 1} 0 R >> >> /Contents {page + 2} 0 R >>".encode(),
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            f"<< /Length {len(contents)} >>\nstream\n".encode() + contents + b"\nendstream",
        ))
    return pdf_objects(objects)


if __name__ == "__main__":
    Path(sys.argv[1]).write_bytes(location_input())
