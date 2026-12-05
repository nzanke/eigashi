import runpy, sys
sys.argv = [sys.argv[0], "--no-yt"]
runpy.run_path("scripts/step2.py", run_name="__main__")
runpy.run_path("scripts/step4.py", run_name="__main__")
runpy.run_path("scripts/step5.py", run_name="__main__")
