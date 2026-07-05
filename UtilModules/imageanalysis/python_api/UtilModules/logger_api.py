import logging
from logging.handlers import TimedRotatingFileHandler
import os


class LogHandler:
    def __init__(self, appname, userid="", trace_log_file_path='logs/trace_logs', exception_log_file_path='logs/exception_logs'):

        # Set up trace log file path
        trace_log_file = os.path.join(trace_log_file_path, "trace.log")
        exception_log_file = os.path.join(exception_log_file_path, "exception.log")

        # Configure logger for the application
        self.logger = logging.getLogger(appname)
        self.logger.setLevel(logging.DEBUG)  # To capture all levels

        self.userid = userid
        self.d = {"userid": userid}

        # Create and configure separate handlers if they do not already exist
        if not self.logger.handlers:
            # Create handler for trace logs
            self._create_trace_handler(trace_log_file)

            # Create handler for exception logs
            self._create_exception_handler(exception_log_file)

            # Set propagation to False to avoid duplication
            self.logger.propagate = False

    def _create_trace_handler(self, trace_log_file):
        """Creates and configures the handler for trace logs (INFO and below)."""
        log_dir = os.path.dirname(trace_log_file)
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)

        trace_handler = TimedRotatingFileHandler(trace_log_file, when='midnight', interval=1, backupCount=3)
        trace_handler.setLevel(logging.INFO)  # Handle only INFO and lower levels

        # Create a formatter and set it for the trace handler
        trace_format = logging.Formatter('%(asctime)s - %(levelname)-8s - TRACE - USERID: %(userid)-8s - %(message)s')
        trace_handler.setFormatter(trace_format)

        # Add a filter to the trace handler to only log INFO and below
        trace_handler.addFilter(lambda record: record.levelno < logging.ERROR)

        # Add the trace handler to the logger
        self.logger.addHandler(trace_handler)

    def _create_exception_handler(self, exception_log_file):
        """Creates and configures the handler for exception logs (ERROR and above)."""
        log_dir = os.path.dirname(exception_log_file)
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)

        exception_handler = TimedRotatingFileHandler(exception_log_file, when='midnight', interval=1, backupCount=3)
        exception_handler.setLevel(logging.ERROR)  # Handle only ERROR and above

        # Create a formatter and set it for the exception handler
        exception_format = logging.Formatter('%(asctime)s - %(levelname)-8s - EXCEPTION - USERID: %(userid)-8s - %(message)s')
        exception_handler.setFormatter(exception_format)

        # Add the exception handler to the logger
        self.logger.addHandler(exception_handler)

    def get_logger(self):
        return self.logger

    def log_message(self, level, message):
        logger = self.get_logger()
        level = level.upper()

        if level == 'DEBUG':
            logger.debug(message, extra=self.d)
        elif level == 'INFO':
            logger.info(message, extra=self.d)
        elif level == 'WARNING':
            logger.warning(message, extra=self.d)
        elif level == 'ERROR':
            logger.error(message, extra=self.d)  # This will go to the exception handler
        elif level == 'CRITICAL':
            logger.critical(message, extra=self.d)
        else:
            raise ValueError("Invalid log level provided")

    def close_logger(self):
        """Closes all handlers of the logger."""
        for handler in self.logger.handlers[:]:
            handler.close()
            self.logger.removeHandler(handler)
