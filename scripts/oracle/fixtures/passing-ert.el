;;; passing-ert.el --- passing ERT fixture for the oracle runner -*- lexical-binding: t; -*-

(ert-deftest oracle-fixture-pass ()
  (should (= 1 1)))
