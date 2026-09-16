class SanityCheckException(Exception):
    def __init__(self, msg, detailed_trace=""):
        super().__init__(msg)
        self.detailed_trace = detailed_trace
