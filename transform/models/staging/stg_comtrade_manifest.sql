-- One line per call, from every run (port of the manifest view in sql/profile/00_setup.sql).
select * from read_json(
    '{{ raw_root() }}/comtrade/run=*/_manifest.jsonl',
    format = 'newline_delimited',
    hive_partitioning = false,          -- paths contain run=..., mode=...: keep them as plain text
    columns = {
        run: 'VARCHAR', logged_at: 'VARCHAR', purpose: 'VARCHAR', request_key: 'VARCHAR',
        status: 'BIGINT', ok: 'BOOLEAN', rows: 'BIGINT', at_cap: 'BOOLEAN',
        file: 'VARCHAR', error: 'VARCHAR', warnings: 'VARCHAR[]'
    }
)
