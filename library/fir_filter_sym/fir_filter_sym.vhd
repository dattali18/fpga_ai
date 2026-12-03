-- fir_filter_sym.vhd (PoC mock stub)
-- Symmetric AXI4-Stream FIR filter with active-low synchronous reset.

library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;

entity fir_filter_sym is
  generic (
    DATA_WIDTH : positive range 8 to 32  := 16;
    NUM_TAPS   : positive range 4 to 128 := 16
  );
  port (
    clk           : in  std_logic;
    rst_n         : in  std_logic;
    s_axis_tvalid : in  std_logic;
    s_axis_tready : out std_logic;
    s_axis_tdata  : in  std_logic_vector(DATA_WIDTH - 1 downto 0);
    s_axis_tlast  : in  std_logic;
    m_axis_tvalid : out std_logic;
    m_axis_tready : in  std_logic;
    m_axis_tdata  : out std_logic_vector(DATA_WIDTH - 1 downto 0);
    m_axis_tlast  : out std_logic
  );
end entity fir_filter_sym;

architecture rtl of fir_filter_sym is
  signal r_valid : std_logic := '0';
  signal r_data  : std_logic_vector(DATA_WIDTH - 1 downto 0) := (others => '0');
  signal r_last  : std_logic := '0';
begin
  -- Minimal registered stub for PoC retrieval/workspace tests.
  s_axis_tready <= (not r_valid) or m_axis_tready;
  m_axis_tvalid <= r_valid;
  m_axis_tdata  <= r_data;
  m_axis_tlast  <= r_last;

  process (clk) is
  begin
    if rising_edge(clk) then
      if rst_n = '0' then
        r_valid <= '0';
        r_data  <= (others => '0');
        r_last  <= '0';
      elsif (not r_valid) = '1' or m_axis_tready = '1' then
        r_valid <= s_axis_tvalid;
        r_data  <= s_axis_tdata;
        r_last  <= s_axis_tlast;
      end if;
    end if;
  end process;
end architecture rtl;
