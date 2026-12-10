# Project CLI Commands

## Introduction
This document provides an overview of the Command Line Interface (CLI) commands available within the project. These commands are designed to facilitate various tasks.

## Available Commands

### Users and Groups

#### 1. "users add"
**Description:** Add a user to the system

**Syntax:**
```bash
$ python main.py users add [OPTIONS] COMMAND [ARGS]...

Options:

--help               Show this message and exit.

Arguments

*    email      TEXT  [default: None] [required]
```

Example:

```bash
$ python main.py users add user@example.com
```

#### 2. "groups add"
**Description:** Add a group to the system

**Syntax:**
```bash
$ python main.py groups add [OPTIONS] COMMAND [ARGS]...

Options:

--help               Show this message and exit.

Arguments

*    name      TEXT  [default: None] [required]
```

Example:

```bash
$ python main.py groups add test-group
```

#### 3. "users add-to-group"
**Description:** Adds a user to a given group

**Syntax:**
```bash
$ python main.py users add-to-group [OPTIONS] COMMAND [ARGS]...

Options:

--help               Show this message and exit.

Arguments

*    email           TEXT  [default: None] [required]
*    group_name      TEXT  [default: None] [required]
```

Example:

```bash
$ python main.py users add-to-group user@example.com test-group
```

### Classifications

Classification seeds use `API_MAIL_MELDING_CONFIRMATION_SERVICE_BELOFTE_DEFAULT`
when `service_level_objective_text` is omitted or set to `"-"`. Explicit text
is preserved, and existing classifications are not overwritten by seeding.
Creating a classification through the API also uses the configured default
when the field is omitted.
Confirmation emails use the stored classification text directly, including
an explicitly stored `"-"`.

Migration `d9a4e7b2c601` backfills existing `"-"` values and sets the database
default using the configuration available when the migration runs. Changing
the configuration later does not rewrite stored text or the database default.
Downgrading restores the `"-"` database default without reverting backfilled text.

### Static forms

#### 1. "static-forms add-primary"
**Description:** Adds the primary form to the system, only one primary form can exist.

**Syntax:**
```bash
$ python main.py static-forms create [OPTIONS]

Options:

--title        TEXT  The title of the primary form [default: None] [required]
--help               Show this message and exit.
```

Example:

```bash
$ python main.py static-forms create
```

or

```bash
$ python main.py static-forms create --title "The primary form."
```