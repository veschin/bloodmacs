;;; skipping-ert.el --- skipping ERT fixture for the oracle runner -*- lexical-binding: t; -*-

(ert-deftest oracle-fixture-skip ()
  (ert-skip "fixture skip"))
