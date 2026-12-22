# Fax

Send a fax with `POST /app/api/7/fax_queue`.

The row needs `fax_uuid` for the fax server, `domain_uuid`, `hostname`, caller ID, `fax_number`, and `fax_status` set to `waiting`.

`fax_base64` is the encoded fax file. TIFF and PDF are accepted when the stored filename uses those suffixes. The API writes the file and queues the row.

Read a stored fax file with `GET /app/api/7/get_fax?uuid={fax_file_uuid}`.
