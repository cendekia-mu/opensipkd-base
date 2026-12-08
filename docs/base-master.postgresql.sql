-- PostgreSQL DDL for the base master tables.
-- public.users must already exist for the user_area foreign key.
-- Printer data is stored in public.text_printers.
-- Python-side ORM defaults are not database defaults.
-- Identity columns follow the base Alembic migrations.

CREATE TABLE public.departemen (
	id INTEGER GENERATED ALWAYS AS IDENTITY,
	parent_id INTEGER,
	kategori VARCHAR(32),
	alamat VARCHAR(255),
	singkat VARCHAR(32),
	level_id SMALLINT,
	nama VARCHAR(128) NOT NULL,
	kode VARCHAR(32) NOT NULL,
	status SMALLINT NOT NULL,
	created TIMESTAMP WITHOUT TIME ZONE,
	updated TIMESTAMP WITHOUT TIME ZONE,
	create_uid INTEGER,
	update_uid INTEGER,
	CONSTRAINT pk_departemen PRIMARY KEY (id),
	CONSTRAINT fk_departemen_parent_id_departemen FOREIGN KEY(parent_id) REFERENCES public.departemen (id)
);

CREATE TABLE public.eselon (
	pangkat VARCHAR(32),
	ruang VARCHAR(1),
	tunjangan BIGINT,
	nama VARCHAR(128) NOT NULL,
	kode VARCHAR(32) NOT NULL,
	status SMALLINT NOT NULL,
	created TIMESTAMP WITHOUT TIME ZONE,
	updated TIMESTAMP WITHOUT TIME ZONE,
	create_uid INTEGER,
	update_uid INTEGER,
	id INTEGER GENERATED ALWAYS AS IDENTITY,
	CONSTRAINT pk_eselon PRIMARY KEY (id)
);

CREATE TABLE public.pangkat (
	pangkat VARCHAR(32),
	ruang VARCHAR(1),
	nama VARCHAR(128) NOT NULL,
	kode VARCHAR(32) NOT NULL,
	status SMALLINT NOT NULL,
	created TIMESTAMP WITHOUT TIME ZONE,
	updated TIMESTAMP WITHOUT TIME ZONE,
	create_uid INTEGER,
	update_uid INTEGER,
	id INTEGER GENERATED ALWAYS AS IDENTITY,
	CONSTRAINT pk_pangkat PRIMARY KEY (id)
);

CREATE TABLE public.res_provinsi (
	kategori VARCHAR(32),
	ibu_kota VARCHAR(64),
	nama VARCHAR(128) NOT NULL,
	kode VARCHAR(32) NOT NULL,
	status SMALLINT NOT NULL,
	created TIMESTAMP WITHOUT TIME ZONE,
	updated TIMESTAMP WITHOUT TIME ZONE,
	create_uid INTEGER,
	update_uid INTEGER,
	id INTEGER GENERATED ALWAYS AS IDENTITY,
	CONSTRAINT pk_res_provinsi PRIMARY KEY (id)
);

CREATE TABLE public.text_printers (
	is_epson INTEGER,
	queue VARCHAR(16),
	port INTEGER,
	timeout INTEGER,
	user_id INTEGER NOT NULL,
	nama VARCHAR(128) NOT NULL,
	kode VARCHAR(32) NOT NULL,
	status SMALLINT NOT NULL,
	created TIMESTAMP WITHOUT TIME ZONE,
	updated TIMESTAMP WITHOUT TIME ZONE,
	create_uid INTEGER,
	update_uid INTEGER,
	id INTEGER GENERATED ALWAYS AS IDENTITY,
	CONSTRAINT pk_text_printers PRIMARY KEY (id)
);

CREATE TABLE public.jabatan (
	jenis SMALLINT,
	nama_lain VARCHAR(128),
	nama_pendek VARCHAR(128),
	eselon_id SMALLINT,
	nama VARCHAR(128) NOT NULL,
	kode VARCHAR(32) NOT NULL,
	status SMALLINT NOT NULL,
	created TIMESTAMP WITHOUT TIME ZONE,
	updated TIMESTAMP WITHOUT TIME ZONE,
	create_uid INTEGER,
	update_uid INTEGER,
	id INTEGER GENERATED ALWAYS AS IDENTITY,
	CONSTRAINT pk_jabatan PRIMARY KEY (id),
	CONSTRAINT fk_jabatan_eselon_id_eselon FOREIGN KEY(eselon_id) REFERENCES public.eselon (id)
);

CREATE TABLE public.res_dati2 (
	kategori VARCHAR(32),
	ibu_kota VARCHAR(64),
	provinsi_id SMALLINT,
	nama VARCHAR(128) NOT NULL,
	kode VARCHAR(32) NOT NULL,
	status SMALLINT NOT NULL,
	created TIMESTAMP WITHOUT TIME ZONE,
	updated TIMESTAMP WITHOUT TIME ZONE,
	create_uid INTEGER,
	update_uid INTEGER,
	id INTEGER GENERATED ALWAYS AS IDENTITY,
	CONSTRAINT pk_res_dati2 PRIMARY KEY (id),
	CONSTRAINT fk_res_dati2_provinsi_id_res_provinsi FOREIGN KEY(provinsi_id) REFERENCES public.res_provinsi (id)
);

CREATE TABLE public.res_kecamatan (
	ibu_kota VARCHAR(64),
	dati2_id SMALLINT,
	nama VARCHAR(128) NOT NULL,
	kode VARCHAR(32) NOT NULL,
	status SMALLINT NOT NULL,
	created TIMESTAMP WITHOUT TIME ZONE,
	updated TIMESTAMP WITHOUT TIME ZONE,
	create_uid INTEGER,
	update_uid INTEGER,
	id INTEGER GENERATED ALWAYS AS IDENTITY,
	CONSTRAINT pk_res_kecamatan PRIMARY KEY (id),
	CONSTRAINT fk_res_kecamatan_dati2_id_res_dati2 FOREIGN KEY(dati2_id) REFERENCES public.res_dati2 (id)
);

CREATE TABLE public.res_desa (
	kategori VARCHAR(32),
	kecamatan_id SMALLINT,
	nama VARCHAR(128) NOT NULL,
	kode VARCHAR(32) NOT NULL,
	status SMALLINT NOT NULL,
	created TIMESTAMP WITHOUT TIME ZONE,
	updated TIMESTAMP WITHOUT TIME ZONE,
	create_uid INTEGER,
	update_uid INTEGER,
	id INTEGER GENERATED ALWAYS AS IDENTITY,
	CONSTRAINT pk_res_desa PRIMARY KEY (id),
	CONSTRAINT fk_res_desa_kecamatan_id_res_kecamatan FOREIGN KEY(kecamatan_id) REFERENCES public.res_kecamatan (id)
);

CREATE TABLE public.partner (
	kelurahan VARCHAR(128),
	kecamatan VARCHAR(128),
	kota VARCHAR(128),
	provinsi VARCHAR(128),
	rt VARCHAR(3),
	rw VARCHAR(3),
	tempat_lahir VARCHAR(128),
	tgl_lahir TIMESTAMP WITHOUT TIME ZONE,
	jenis_kelamin VARCHAR(1),
	gol_darah VARCHAR(2),
	agama VARCHAR(32),
	perkawinan VARCHAR(2),
	pekerjaan VARCHAR(32),
	kewarganegaraan VARCHAR(10),
	provinsi_id INTEGER,
	dati2_id INTEGER,
	kecamatan_id INTEGER,
	desa_id INTEGER,
	company_id INTEGER,
	nip VARCHAR(32),
	idcard VARCHAR(256),
	status INTEGER,
	alamat_1 VARCHAR(128),
	alamat_2 VARCHAR(128),
	email VARCHAR(40),
	phone VARCHAR(16),
	fax VARCHAR(16),
	mobile VARCHAR(16),
	website VARCHAR(64),
	is_vendor SMALLINT NOT NULL,
	is_customer SMALLINT NOT NULL,
	nama VARCHAR(128) NOT NULL,
	kode VARCHAR(32) NOT NULL,
	created TIMESTAMP WITHOUT TIME ZONE,
	updated TIMESTAMP WITHOUT TIME ZONE,
	create_uid INTEGER,
	update_uid INTEGER,
	id INTEGER GENERATED ALWAYS AS IDENTITY,
	CONSTRAINT pk_partner PRIMARY KEY (id),
	CONSTRAINT fk_partner_provinsi_id_res_provinsi FOREIGN KEY(provinsi_id) REFERENCES public.res_provinsi (id),
	CONSTRAINT fk_partner_dati2_id_res_dati2 FOREIGN KEY(dati2_id) REFERENCES public.res_dati2 (id),
	CONSTRAINT fk_partner_kecamatan_id_res_kecamatan FOREIGN KEY(kecamatan_id) REFERENCES public.res_kecamatan (id),
	CONSTRAINT fk_partner_desa_id_res_desa FOREIGN KEY(desa_id) REFERENCES public.res_desa (id)
);

CREATE TABLE public.user_area (
	user_id INTEGER,
	desa_id INTEGER,
	id INTEGER GENERATED ALWAYS AS IDENTITY,
	CONSTRAINT pk_user_area PRIMARY KEY (id),
	CONSTRAINT fk_user_area_user_id_users FOREIGN KEY(user_id) REFERENCES public.users (id),
	CONSTRAINT fk_user_area_desa_id_res_desa FOREIGN KEY(desa_id) REFERENCES public.res_desa (id)
);

CREATE TABLE public.partner_departemen (
	partner_id INTEGER,
	departemen_id INTEGER,
	jabatan_id SMALLINT,
	mulai TIMESTAMP WITHOUT TIME ZONE,
	selesai TIMESTAMP WITHOUT TIME ZONE,
	id INTEGER GENERATED ALWAYS AS IDENTITY,
	CONSTRAINT pk_partner_departemen PRIMARY KEY (id),
	CONSTRAINT partner_dept_uq UNIQUE (partner_id, departemen_id, jabatan_id, mulai),
	CONSTRAINT fk_partner_departemen_partner_id_partner FOREIGN KEY(partner_id) REFERENCES public.partner (id),
	CONSTRAINT fk_partner_departemen_departemen_id_departemen FOREIGN KEY(departemen_id) REFERENCES public.departemen (id),
	CONSTRAINT fk_partner_departemen_jabatan_id_jabatan FOREIGN KEY(jabatan_id) REFERENCES public.jabatan (id)
);
