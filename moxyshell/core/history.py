class HistoryNavigator:

    def __init__(self, history):

        self.history = tuple(history)

        self.position = len(self.history)

        self.draft = ""

    def previous(self, current=""):

        if not self.history:
            return current

        if self.position == len(self.history):
            self.draft = current

        if self.position > 0:
            self.position -= 1

        return self.history[self.position]

    def next(self, current=""):

        if not self.history:
            return current

        if self.position == len(self.history):
            return current

        self.position += 1

        if self.position == len(self.history):

            return self.draft

        return self.history[self.position]

    def reset(self):

        self.position = len(self.history)
        self.draft = ""
