#include "chimera/pty.h"
#include <cassert>
#include <cstdint>
#include <cstring>

int main() {
    assert(koronos_pty_init()==0);
    uint32_t master=0,slave=0;
    assert(koronos_pty_create(10,&master,&slave)==0);
    assert(koronos_pty_read(master,10,nullptr,0)==0);
    assert(koronos_pty_write(master,10,nullptr,0)==0);
    const char input[]="hello\n";
    assert(koronos_pty_write(master,10,input,sizeof(input)-1)==static_cast<int64_t>(sizeof(input)-1));
    assert(koronos_pty_readable(slave,10)==sizeof(input)-1);
    char buffer[32]={};
    assert(koronos_pty_read(slave,10,buffer,sizeof(buffer))==static_cast<int64_t>(sizeof(input)-1));
    assert(std::memcmp(buffer,input,sizeof(input)-1)==0);
    const char output[]="world\n";
    assert(koronos_pty_write(slave,10,output,sizeof(output)-1)==static_cast<int64_t>(sizeof(output)-1));
    std::memset(buffer,0,sizeof(buffer));
    assert(koronos_pty_read(master,10,buffer,sizeof(buffer))==static_cast<int64_t>(sizeof(output)-1));
    assert(std::memcmp(buffer,output,sizeof(output)-1)==0);

    assert(koronos_pty_set_owner(slave,10,20)==0);
    assert(koronos_pty_read(slave,10,buffer,sizeof(buffer))==-9);
    assert(koronos_pty_write(slave,20,output,sizeof(output)-1)==static_cast<int64_t>(sizeof(output)-1));

    koronos_pty_winsize size{40,120,0,0},actual{};
    assert(koronos_pty_set_winsize(master,10,&size)==0);
    assert(koronos_pty_get_winsize(slave,20,&actual)==0);
    assert(actual.rows==40 && actual.columns==120);

    assert(koronos_pty_close(master,10)==0);
    assert(koronos_pty_write(slave,20,output,1)==-32);
    assert(koronos_pty_read(slave,20,buffer,sizeof(buffer))==-5);
    assert(koronos_pty_close(slave,20)==0);
    assert(koronos_pty_read(slave,20,buffer,sizeof(buffer))==-9);

    assert(koronos_pty_create(30,&master,&slave)==0);
    // Canonical TTY line discipline: buffering, echo, erase, kill, EOF and SIGINT event.
    koronos_pty_termios termios{KORONOS_TTY_ICANON|KORONOS_TTY_ECHO|KORONOS_TTY_ISIG,0x7F,0x15,0x04,0x03,'\n'};
    assert(koronos_pty_set_termios(master,30,&termios)==0);
    koronos_pty_termios actual_termios{};
    assert(koronos_pty_get_termios(slave,30,&actual_termios)==0);
    assert(actual_termios.flags==termios.flags);
    assert(koronos_pty_set_termios(slave,30,&termios)==-13);
    const char empty_erase='\x7F';
    assert(koronos_pty_write(master,30,&empty_erase,1)==1);
    assert(koronos_pty_read(master,30,buffer,sizeof(buffer))==-11);
    const char partial[]="hel";
    assert(koronos_pty_write(master,30,partial,3)==3);
    assert(koronos_pty_set_termios(master,30,&termios)==-16);
    assert(koronos_pty_read(slave,30,buffer,sizeof(buffer))==-11);
    const char erase='\x7F';
    assert(koronos_pty_write(master,30,&erase,1)==1);
    const char finish[]="lo\n";
    assert(koronos_pty_write(master,30,finish,3)==3);
    std::memset(buffer,0,sizeof(buffer));
    assert(koronos_pty_read(slave,30,buffer,sizeof(buffer))==5);
    assert(std::memcmp(buffer,"helo\n",5)==0);
    std::memset(buffer,0,sizeof(buffer));
    const char expected_echo[]="hel\b \blo\n";
    assert(koronos_pty_read(master,30,buffer,sizeof(buffer))==static_cast<int64_t>(sizeof(expected_echo)-1));
    assert(std::memcmp(buffer,expected_echo,sizeof(expected_echo)-1)==0);

    const char kill_input[]="bad\x15ok\n";
    assert(koronos_pty_write(master,30,kill_input,sizeof(kill_input)-1)==static_cast<int64_t>(sizeof(kill_input)-1));
    std::memset(buffer,0,sizeof(buffer));
    assert(koronos_pty_read(slave,30,buffer,sizeof(buffer))==3);
    assert(std::memcmp(buffer,"ok\n",3)==0);

    const char eof_input[]="xyz\x04";
    assert(koronos_pty_write(master,30,eof_input,sizeof(eof_input)-1)==static_cast<int64_t>(sizeof(eof_input)-1));
    std::memset(buffer,0,sizeof(buffer));
    assert(koronos_pty_read(slave,30,buffer,sizeof(buffer))==3);
    assert(std::memcmp(buffer,"xyz",3)==0);
    assert(koronos_pty_read(slave,30,buffer,sizeof(buffer))==-11);
    const char empty_eof='\x04';
    assert(koronos_pty_write(master,30,&empty_eof,1)==1);
    assert(koronos_pty_read(slave,30,buffer,sizeof(buffer))==0);

    const char interrupt='\x03';
    assert(koronos_pty_write(master,30,&interrupt,1)==1);
    assert(koronos_pty_take_signal(master,30)==KORONOS_TTY_SIGINT);
    assert(koronos_pty_take_signal(master,30)==0);
    assert(koronos_pty_read(slave,30,buffer,sizeof(buffer))==-11);

    termios.flags=0;
    assert(koronos_pty_set_termios(master,30,&termios)==0);
    const char raw[]="raw";
    assert(koronos_pty_write(master,30,raw,3)==3);
    assert(koronos_pty_read(slave,30,buffer,sizeof(buffer))==3);
    assert(std::memcmp(buffer,raw,3)==0);

    char large[KORONOS_PTY_BUFFER_CAPACITY];
    std::memset(large,'x',sizeof(large));
    assert(koronos_pty_write(master,30,large,sizeof(large))==KORONOS_PTY_BUFFER_CAPACITY);
    assert(koronos_pty_write(master,30,large,1)==-11);
    assert(koronos_pty_read(slave,30,buffer,sizeof(buffer))==static_cast<int64_t>(sizeof(buffer)));
    assert(koronos_pty_writable(master,30)==sizeof(buffer));
    return 0;
}
