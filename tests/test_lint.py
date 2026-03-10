def badly_formatted_function(x, y, z):
    """
    A badly formatted function to test the linting tool.

    Args:
        x: First parameter
        y: Second parameter
        z: Third parameter

    Returns:
        The sum of the three parameters
    """
    result = x + y + z
    if result > 10:
        return result + 1
    else:
        return result - 1


class PoorlyFormattedClass:
    def __init__(self, name):
        self.name = name
        self.value = 0

    def update_value(self, new_value):
        self.value = new_value
        return self.value


def another_poorly_formatted(a, b, c):
    import requests

    # Extra spaces and bad alignment
    result = a + b + c
    if result > 20:
        return "large"
    else:
        return "small"


if __name__ == "__main__":
    test = PoorlyFormattedClass("test")
    test.update_value(5)
    result = badly_formatted_function(1, 2, 3)
    print(f"Result: {result}")

    # More unformatted code
    mylist = [1, 2, 3, 4]
    for i in mylist:
        print(i)
