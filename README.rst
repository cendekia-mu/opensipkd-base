Basis Aplikasi OpenSIPKD
========================

Ini adalah basis dari seluruh aplikasi.


Pemasangan
----------

Pasang paket Debian yang dibutuhkan::

    $ sudo apt install libxml2-dev libxslt1-dev libtiff5-dev libjpeg8-dev zlib1g-dev libfreetype6-dev liblcms2-dev libwebp-dev

Buat Python Virtual Environment::

    $ python3.12 -m venv ~/env
    $ ~/env/bin/pip install --upgrade pip setuptools wheel

Unduh source-nya::

    $ git clone https://git.opensipkd.com/aa.gusti/opensipkd-base -b v5.0

Pasang::

    $ ~/env/bin/pip install opensipkd-base/ 

Buat databasenya. Lalu salin file konfigurasi::

    $ cp development.ini.tpl live.ini

Sesuaikan database profile dan log file. Lalu buat tabelnya::

    $ ~/env/bin/osipkd-db-init live.ini

Jalankan web server::

    $ ~/env/bin/pserve live.ini

Di web browser buka `http://localhost:6543/login <http://localhost:6543>`_
 

Konfigurasi JasperReports
-------------------------

Untuk menggunakan laporan Jasper, tambahkan konfigurasi berikut ke ``live.ini``
dan sesuaikan path dengan lokasi Java serta driver JDBC::

    jasper.java_home = /usr/lib/jvm/java-17-openjdk-amd64
    jasper.jdbc_dir = %(here)s/jdbc_drivers
    jasper.jvm_opts = -Xms256m -Xmx512m

``jasper.java_home`` dapat dihilangkan jika environment variable ``JAVA_HOME``
sudah diatur. ``jasper.jdbc_dir`` harus menunjuk ke folder yang berisi file JAR
driver JDBC untuk database yang digunakan, misalnya driver PostgreSQL atau Oracle.

Untuk Windows, gunakan path yang sesuai, misalnya::

    jasper.java_home = C:\Program Files\Java\jdk-17
    jasper.jdbc_dir = %(here)s\jdbc_drivers


Bila Digunakan di Paket Lain
----------------------------

Di paket lainnya pada file ``pyproject.toml`` section ``[project]`` baris ``dependencies`` tambahkan::

    dependencies = [
        ...
        'opensipkd-base @ git+https://git.opensipkd.com/aa.gusti/opensipkd-base.git#beta-4.2',
        ]


Publikasi
---------

Saat dipublikasikan maka pastikan otomatis hidup saat komputer aktif. Silakan lihat
`dokumentasi ini <https://wiki.opensipkd.com/doku.php?id=panduan:python:pyramid-sebagai-daemon>`_
untuk penjelasan lebih lanjut, termasuk konfigurasi Nginx.
