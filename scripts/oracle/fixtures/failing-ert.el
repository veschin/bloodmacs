;;; failing-ert.el --- failing ERT fixture for the oracle runner -*- lexical-binding: t; -*-

(ert-deftest oracle-fixture-fail ()
  (should (= 1 2)))
