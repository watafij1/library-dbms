CREATE TABLE books (
    book_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title text NOT NULL CHECK (btrim(title) <> ''),
    isbn text UNIQUE
);

CREATE TABLE authors (
    author_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL CHECK (btrim(name) <> '')
);

CREATE TABLE book_authors (
    book_id bigint NOT NULL REFERENCES books (book_id),
    author_id bigint NOT NULL REFERENCES authors (author_id),
    PRIMARY KEY (book_id, author_id)
);

CREATE TABLE book_copies (
    copy_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    book_id bigint NOT NULL REFERENCES books (book_id),
    barcode text NOT NULL UNIQUE CHECK (btrim(barcode) <> '')
);

CREATE TABLE members (
    member_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL CHECK (btrim(name) <> ''),
    email text NOT NULL UNIQUE CHECK (
        email = lower(btrim(email)) AND email ~ '^[^@[:space:]]+@[^@[:space:]]+$'
    )
);

CREATE TABLE loans (
    loan_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    copy_id bigint NOT NULL REFERENCES book_copies (copy_id),
    member_id bigint NOT NULL REFERENCES members (member_id),
    checkout_date date NOT NULL DEFAULT CURRENT_DATE,
    due_date date NOT NULL CHECK (due_date >= checkout_date),
    return_date date CHECK (return_date >= checkout_date)
);

-- This constraint also prevents two simultaneous checkouts of the same copy.
CREATE UNIQUE INDEX loans_one_open_per_copy
    ON loans (copy_id) WHERE return_date IS NULL;

CREATE VIEW book_catalog AS
SELECT b.book_id, b.title, b.isbn,
       COALESCE((
           SELECT string_agg(a.name, ', ' ORDER BY a.name)
           FROM book_authors AS ba
           JOIN authors AS a ON a.author_id = ba.author_id
           WHERE ba.book_id = b.book_id
       ), '') AS authors,
       count(c.copy_id) AS total_copies,
       count(c.copy_id) FILTER (WHERE l.loan_id IS NULL) AS available_copies
FROM books AS b
LEFT JOIN book_copies AS c ON c.book_id = b.book_id
LEFT JOIN loans AS l ON l.copy_id = c.copy_id AND l.return_date IS NULL
GROUP BY b.book_id;

CREATE VIEW available_copies AS
SELECT c.copy_id, c.barcode, b.title
FROM book_copies AS c
JOIN books AS b ON b.book_id = c.book_id
WHERE NOT EXISTS (
    SELECT 1 FROM loans AS l
    WHERE l.copy_id = c.copy_id AND l.return_date IS NULL
);

CREATE VIEW open_loans AS
SELECT l.loan_id, l.copy_id, l.member_id, l.checkout_date, l.due_date,
       b.title, c.barcode, m.name AS member_name
FROM loans AS l
JOIN book_copies AS c ON c.copy_id = l.copy_id
JOIN books AS b ON b.book_id = c.book_id
JOIN members AS m ON m.member_id = l.member_id
WHERE l.return_date IS NULL;

CREATE VIEW overdue_loans AS
SELECT loan_id, title, barcode, member_name, due_date,
       CURRENT_DATE - due_date AS days_overdue
FROM open_loans
WHERE due_date < CURRENT_DATE;

CREATE FUNCTION checkout_book(p_copy_id bigint, p_member_id bigint)
RETURNS bigint LANGUAGE sql AS $$
    INSERT INTO loans (copy_id, member_id, due_date)
    VALUES (p_copy_id, p_member_id, CURRENT_DATE + 14)
    RETURNING loan_id;
$$;

CREATE FUNCTION return_book(p_loan_id bigint)
RETURNS bigint LANGUAGE sql AS $$
    UPDATE loans
    SET return_date = CURRENT_DATE
    WHERE loan_id = p_loan_id AND return_date IS NULL
    RETURNING loan_id;
$$;
