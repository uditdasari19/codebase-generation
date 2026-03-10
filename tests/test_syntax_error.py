def function_with_syntax_error():
    """
    This function has a syntax error to test our model to fix it.
    """

    if True:
        print("This will cause a syntax error")
    print("This is improperly indented")
    return "This function has syntax errors"

class TestClass:
    def __init__(self):
        self.value = 42
    def broken_method(self, x, y):
        return x + y
if __name__ == "__main__":
    test = TestClass()
    print("Running with syntax errors")