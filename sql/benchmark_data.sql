CREATE FUNCTION load_benchmark_data(p_loan_count integer, p_report_date date)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE
    copy_count integer := p_loan_count / 10;
    book_count integer := copy_count / 4;
    member_count integer := p_loan_count / 20;
    author_count integer := book_count / 2;
BEGIN
    INSERT INTO authors (name)
    SELECT 'Benchmark author ' || n FROM generate_series(1, author_count) AS n;

    INSERT INTO books (title)
    SELECT 'Benchmark title ' || n FROM generate_series(1, book_count) AS n;

    INSERT INTO book_authors (book_id, author_id)
    SELECT book_id, (book_id - 1) % author_count + 1 FROM books;

    INSERT INTO book_copies (book_id, barcode)
    SELECT (n - 1) % book_count + 1, 'BENCH-' || n
    FROM generate_series(1, copy_count) AS n;

    INSERT INTO members (name, email)
    SELECT 'Benchmark member ' || n, 'member' || n || '@example.com'
    FROM generate_series(1, member_count) AS n;

    -- Cycle through the copies. The 5% of loans left open use distinct copies.
    WITH generated AS (
        SELECT n,
               (n - 1) % copy_count + 1 AS copy_id,
               (n * 31 - 1) % member_count + 1 AS member_id,
               CASE
                   WHEN n <= p_loan_count * 95 / 100
                       THEN p_report_date - 100 - (9 - (n - 1) / copy_count) * 60 + n % 31
                   WHEN n <= p_loan_count * 97 / 100
                       THEN p_report_date - (n % 30 + 1)
                   ELSE p_report_date + n % 14
               END AS due_date
        FROM generate_series(1, p_loan_count) AS n
    )
    INSERT INTO loans (copy_id, member_id, checkout_date, due_date, return_date)
    SELECT copy_id, member_id, due_date - 14, due_date,
           CASE WHEN n <= p_loan_count * 95 / 100 THEN due_date + n % 7 - 5 END
    FROM generated;
END;
$$;
