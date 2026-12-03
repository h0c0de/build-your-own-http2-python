"""Transport memori berpasangan untuk uji Koneksi."""


class Saluran:
    def __init__(self):
        self.masuk = bytearray()
        self.lawan = None

    def kirim(self, data):
        self.lawan.masuk += data

    def ambil(self):
        data = bytes(self.masuk)
        self.masuk.clear()
        return data


def pasangan():
    a, b = Saluran(), Saluran()
    a.lawan, b.lawan = b, a
    return a, b
