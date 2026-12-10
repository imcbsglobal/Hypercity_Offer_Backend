# Invoice Upload API

## `POST /api/invoices/upload/`

Uploads an invoice PDF to project storage and creates a record in `invoice_master`.

- **Auth:** Public (no token required)
- **Method:** `POST`
- **URL:** `/api/invoices/upload/`
- **Content-Type:** `multipart/form-data`
- **Storage:** Uses Django default storage (Cloudflare R2 when `CLOUDFLARE_R2_ENABLED=true`, otherwise local media)

## Request Fields (form-data)

| Field | Type | Required | Description |
|---|---|---|---|
| `file` | File (PDF) | Yes | Invoice PDF file. Max size: 10 MB. |
| `phone_number` | String | Yes | Customer phone number. Normalized to 10 digits. |
| `title` | String | No | Invoice title. Default: `My Invoice`. |
| `uploaded_by` | String | No | Uploader label. Default: `user_<phone_number>`. |
| `slno` | Integer | No | Invoice serial number. If provided, sync fields are auto-filled from `acc_invmast_sync` (latest match by `slno`). |

**Not accepted in request body:** `invdate`, `customerid`, `nettotal`, `client_id`, `synced_at`  
These are populated automatically from `acc_invmast_sync` when a matching `slno` is found.

## Example Request (cURL)

```bash
curl -X POST "https://<host>/api/invoices/upload/" \
  -F "file=@technicalsupport.pdf" \
  -F "phone_number=7306969819" \
  -F "title=My Invoice" \
  -F "uploaded_by=user_7306969819" \
  -F "slno=4567"
```

## Example Request (form-data)

```text
file: (binary PDF)
phone_number: 7306969819
title: My Invoice
uploaded_by: user_7306969819
slno: 4567
```

## Success Response

**Status:** `201 Created`

```json
{
  "id": "ced9636f-f61c-48c6-8e50-1cb5acb134e1",
  "title": "My Invoice",
  "original_filename": "technicalsupport.pdf",
  "file_url": "https://<r2-public-url>/pdf_invoices/7306969819/542b1590c46242c189d669b932c9a58a_technicalsupport.pdf",
  "file_key": "pdf_invoices/7306969819/542b1590c46242c189d669b932c9a58a_technicalsupport.pdf",
  "file_size": 118622,
  "uploaded_by": "user_7306969819",
  "phone_number": "7306969819",
  "uploaded_at": "2026-04-28T11:27:10.556380+05:30",
  "slno": 4567,
  "invdate": "2026-05-20",
  "customerid": "13744",
  "nettotal": "1299.500",
  "client_id": "hypercity-main",
  "synced_at": "2026-05-20T08:15:30Z"
}
```

## Validation / Error Responses

**Status:** `400 Bad Request`

Examples:

```json
{
  "file": ["No file was submitted."]
}
```

```json
{
  "phone_number": ["A valid phone number is required."]
}
```

```json
{
  "file": ["Only PDF files are allowed."]
}
```

```json
{
  "file": ["File size must be 10 MB or less."]
}
```

## Notes

- `slno`, `invdate`, `customerid`, `nettotal`, `client_id`, and `synced_at` are nullable.
- If `slno` is omitted, or no matching row is found in `acc_invmast_sync`, sync fields are returned as `null`.
- When `slno` matches multiple sync rows, the latest `acc_invmast_sync` record (`synced_at`, then `id`) is used.
- Uploaded records are available via `GET /api/synctool/my-invoices/` (JWT-authenticated, returns invoices for the logged-in user's phone number).
- A successful upload also creates an in-app notification and sends an FCM push to the active app user whose phone matches `phone_number` (last 10 digits). Users without an FCM token still receive the in-app notification. The push data payload includes `type=invoice`, `screen=invoice_detail`, `invoice_id`, `invoice_url`, `slno`, `nettotal`, and `invdate`.
