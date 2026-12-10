library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

-- Generic signed/unsigned adder: N-bit wrap or N+1-bit full precision.
-- Registered mode: output/result and valid_out update on each rising edge.
-- Combinational mode: clk/rst are intentionally unused; valid_out = valid_in.
entity arithmetic_adder is
  generic (
    G_WIDTH          : positive := 24;
    G_SIGNED         : boolean  := true;
    G_REGISTERED     : boolean  := true;
    G_FULL_PRECISION : boolean  := true;
    G_RESULT_WIDTH   : positive := 25
  );
  port (
    clk       : in  std_logic;
    rst       : in  std_logic;
    valid_in  : in  std_logic;
    a         : in  std_logic_vector(G_WIDTH - 1 downto 0);
    b         : in  std_logic_vector(G_WIDTH - 1 downto 0);
    valid_out : out std_logic;
    result    : out std_logic_vector(G_RESULT_WIDTH - 1 downto 0)
  );
end entity;

architecture rtl of arithmetic_adder is
  signal sum_value : std_logic_vector(G_RESULT_WIDTH - 1 downto 0);
begin
  assert ((G_FULL_PRECISION and G_RESULT_WIDTH = G_WIDTH + 1) or
          (not G_FULL_PRECISION and G_RESULT_WIDTH = G_WIDTH))
    report "G_RESULT_WIDTH must equal G_WIDTH or G_WIDTH+1 according to G_FULL_PRECISION"
    severity failure;

  gen_signed: if G_SIGNED generate
    sum_value <= std_logic_vector(
      resize(signed(a), G_RESULT_WIDTH) + resize(signed(b), G_RESULT_WIDTH));
  end generate;

  gen_unsigned: if not G_SIGNED generate
    sum_value <= std_logic_vector(
      resize(unsigned(a), G_RESULT_WIDTH) + resize(unsigned(b), G_RESULT_WIDTH));
  end generate;

  gen_comb: if not G_REGISTERED generate
    result <= sum_value;
    valid_out <= valid_in;
  end generate;

  gen_reg: if G_REGISTERED generate
    process(clk)
    begin
      if rising_edge(clk) then
        if rst = '1' then
          result <= (others => '0');
          valid_out <= '0';
        else
          result <= sum_value;
          valid_out <= valid_in;
        end if;
      end if;
    end process;
  end generate;
end architecture;
