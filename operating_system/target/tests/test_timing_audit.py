import unittest

from tools.run_software_os_rtl import audit_clock_reports


CHECKS = '; no_clock ; 0 ;'
UCP = '''
; Illegal Clocks ; 0 ; 0 ;
; Unconstrained Clocks ; 0 ; 0 ;
; Unconstrained Input Ports ; 0 ; 0 ;
; Unconstrained Input Port Paths ; 0 ; 0 ;
; Unconstrained Output Ports ; 0 ; 0 ;
; Unconstrained Output Port Paths ; 0 ; 0 ;
; cpu_clock ; CPU ; Generated ; Constrained ;
'''


class TimingAuditTests(unittest.TestCase):
    def test_constrained_cpu_name_in_status_table_is_not_a_failure(self):
        audit_clock_reports(CHECKS, 'No ignored assignments', UCP)

    def test_unconstrained_count_or_missing_summary_is_rejected(self):
        for report in (UCP.replace('Clocks ; 0 ; 0', 'Clocks ; 1 ; 0'), '',
                       UCP.replace('; Unconstrained Clocks ; 0 ; 0 ;', '')):
            with self.subTest(report=report), self.assertRaises(RuntimeError):
                audit_clock_reports(CHECKS, '', report)

    def test_unclocked_register_or_ignored_clock_is_rejected(self):
        for checks, ignored in (('; no_clock ; 1 ;', ''), ('', ''),
                                (CHECKS, 'create_generated_clock was ignored')):
            with self.subTest(checks=checks), self.assertRaises(RuntimeError):
                audit_clock_reports(checks, ignored, UCP)


if __name__ == '__main__':
    unittest.main()
