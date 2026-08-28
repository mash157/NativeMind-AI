#!/bin/bash
echo "============================================"
echo " NativeMind — Start Server + Run Tests"
echo "============================================"
echo

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "Starting backend server on port 8000..."
cd "$SCRIPT_DIR"
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 &
SERVER_PID=$!

echo "Waiting 5 seconds for server to start..."
sleep 5

echo
echo "Running test suite..."
echo
if [ -n "$1" ]; then
    node "$SCRIPT_DIR/test_pdf_fix.js" "$1"
else
    node "$SCRIPT_DIR/test_pdf_fix.js"
fi
TEST_EXIT=$?

echo
echo "Stopping server..."
kill $SERVER_PID 2>/dev/null
wait $SERVER_PID 2>/dev/null

echo "Done."
exit $TEST_EXIT
