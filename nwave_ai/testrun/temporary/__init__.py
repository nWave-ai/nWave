"""Where a test run's temporary folder lives: on the RAM mount by default, on disk when the declaration says so or RAM cannot
hold it. The decisions are pure modules; ram_folder is the only module that reads or writes the system."""
