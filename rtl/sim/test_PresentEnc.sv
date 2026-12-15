// Functional testbench for PresentEnc (VHDL RTL), test vectors from the
// PRESENT paper (CHES 2007). Prints TEST PASSED / TEST FAILED and ends with $finish.
`timescale 1ns/1ps

module test_PresentEnc;

  localparam real CLK_PERIOD = 10.0;

  logic [63:0] plaintext = '0;
  logic [79:0] key       = '0;
  logic        start     = 1'b0;
  logic        clk       = 1'b0;
  logic        reset     = 1'b1;
  logic [63:0] ciphertext;
  logic        ready;

  int errors = 0;

  PresentEnc uut (
    .plaintext (plaintext),
    .key       (key),
    .ciphertext(ciphertext),
    .start     (start),
    .clk       (clk),
    .reset     (reset),
    .ready     (ready)
  );

  always #(CLK_PERIOD/2) clk = ~clk;

  // Encrypt one block and compare with the expected ciphertext.
  task automatic encrypt(input int n, input logic [63:0] pt, input logic [79:0] k,
                         input logic [63:0] expected);
    @(negedge clk);
    plaintext = pt;
    key       = k;
    start     = 1'b1;
    @(negedge clk iff ready);
    if (ciphertext !== expected) begin
      $error("Test case %0d FAILED: got %h, expected %h", n, ciphertext, expected);
      errors++;
    end else begin
      $display("Test case %0d successful: %h", n, ciphertext);
    end
    start = 1'b0;            // back to NOP before the next block
    @(negedge clk);
  endtask

  initial begin
    #100 reset = 1'b0;

    encrypt(1, 64'h0000000000000000, 80'h00000000000000000000, 64'h5579c1387b228445);
    encrypt(2, 64'h0000000000000000, 80'hffffffffffffffffffff, 64'he72c46c0f5945049);
    encrypt(3, 64'hffffffffffffffff, 80'h00000000000000000000, 64'ha112ffc72f68417b);
    encrypt(4, 64'hffffffffffffffff, 80'hffffffffffffffffffff, 64'h3333dcd3213210d2);

    if (errors == 0) $display("TEST PASSED");
    else             $display("TEST FAILED: %0d error(s)", errors);
    $finish;
  end

  // Safety net: never hang if ready never rises.
  initial begin
    #100us;
    $display("TEST FAILED: timeout");
    $finish;
  end

endmodule
