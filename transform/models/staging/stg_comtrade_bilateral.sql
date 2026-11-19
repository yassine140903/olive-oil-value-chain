-- Clean total rows (C00 / motCode 0 / partner2Code 0) of the classic bilateral files, HS4 and HS6, with value and weight
-- (D9). Codes as reported: cmd_code and classification_code are not converted between HS vintages (D3).
{{ comtrade_clean_rows('stg_comtrade_bilateral_raw') }}
